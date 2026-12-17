# Kiểm tra quyền và capability của bản ký để phân phối

> **Chương:** Ký và phân phối.  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng di động trên Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền; đánh giá giải pháp đa nền tảng khi phù hợp.  
> **Đích kiểm chứng:** Bản đã ký có đúng quyền và capability cần cho sản phẩm, không mang quyền thừa từ bản phát triển hoặc thư viện, được kênh phân phối cho phép và xử lý đúng khi hệ điều hành/người dùng không cho truy cập.  
> **Giới hạn thực hành:** Các hiện vật, kết quả lỗi và danh tính trong bài là dữ liệu giả lập. Những lệnh dưới đây là hướng dẫn kiểm trên bản build được phép; bài không báo đã build, ký, cài thiết bị hay phát hành thực tế. Cú pháp công cụ, điều kiện entitlement và chính sách cửa hàng phải đối chiếu với phiên bản nền tảng dùng khi triển khai.

Một ứng dụng có chữ ký hợp lệ vẫn có thể không chụp được ảnh, không mở được container chia sẻ, không nhận push hoặc bị cửa hàng từ chối vì mang capability không được cấp. Một bản khác có thể làm được mọi tác vụ QA yêu cầu nhưng xin cả microphone, danh bạ và quyền nền mà sản phẩm không dùng. Hai bản đều cần sửa: kiểm tra chỉ nhằm tìm quyền thiếu sẽ bỏ qua quyền thừa; kiểm tra chỉ đọc project settings sẽ bỏ qua cấu hình được thay khi merge, archive, export hoặc xử lý bởi cửa hàng.

Bài học này xem quyền và capability như một **hợp đồng có bằng chứng giữa nhu cầu sản phẩm, cấu hình đóng gói, chữ ký, nhà cung cấp và trạng thái thiết bị**. Phạm vi là kiểm hợp đồng ấy ở bản phân phối. Việc sao lưu/xoay vòng khóa ký và việc quản lý application identifier được nhắc đến như điều kiện đầu vào, không triển khai lại toàn bộ quy trình của các chủ đề đó.

## 1. Mục tiêu, phạm vi và câu hỏi cần trả lời

### 1.1. Kết quả học tập

Sau khi học, người học có thể:

1. Phân biệt quyền khai báo, quyền được nền tảng cho phép và quyền đang được cấp ở một lần chạy.
2. Giải thích vì sao Android permission không tương đương một iOS entitlement.
3. Đọc quyền và bề mặt truy cập của manifest đã đóng gói, thay vì chỉ đọc manifest nguồn.
4. Đọc entitlements trong chữ ký của từng executable iOS và so với provisioning thích hợp.
5. Phân biệt entitlement với purpose string, background mode, privacy manifest và khai báo cửa hàng.
6. Tìm quyền do SDK hoặc plugin thêm vào và xác định ai chịu trách nhiệm về chúng.
7. Kiểm phần thiếu, phần thừa, giá trị sai môi trường và giá trị đúng nhưng đặt nhầm target.
8. Thiết kế kiểm tĩnh trước upload cùng kiểm động trên kênh phân phối dự kiến.
9. Kiểm denied, revoked, limited, restricted và interrupted access mà không làm mất dữ liệu ngoại tuyến.
10. Tự xây policy có required/optional/forbidden, comparator đúng kiểu và trạng thái UNKNOWN rõ ràng.
11. Ghi kết quả gắn artifact hash, distribution stage, OS, target và evidence.
12. Đưa ra quyết định phát hành theo lỗi bắt buộc, không theo một tỷ lệ PASS tổng hợp.

### 1.2. Bốn câu hỏi xuyên suốt

| Câu hỏi | Nguồn trả lời chính | Điều nguồn đó không thay thế |
| --- | --- | --- |
| Sản phẩm thực sự cần truy cập gì? | Đặc tả tính năng, luồng dữ liệu, threat model | Không chứng minh binary đã khai báo đúng |
| Bản phân phối thực sự yêu cầu gì? | Manifest/Info.plist/entitlements của artifact | Không chứng minh người dùng đã đồng ý |
| Kênh và nền tảng có cho phép không? | Profile, developer resource, store validation | Không bảo đảm API thành công ở mọi thời điểm |
| Khi truy cập bị từ chối, app giữ dữ liệu thế nào? | Device/integration test có trạng thái cụ thể | Không thay phân quyền dữ liệu ở backend |

Bốn câu trả lời phải liên kết được với **cùng release candidate**. Một ảnh chụp Xcode của RC1 và một APK RC2 không tạo thành hồ sơ hợp lệ cho RC3, dù tên sản phẩm không đổi.

### 1.3. Capability không phải lời hứa về tài nguyên

Trong bài, *capability* là khả năng nền tảng hoặc dịch vụ cho phép ứng dụng sử dụng theo cấu hình và điều kiện cụ thể. Ví dụ iOS App Groups cần entitlement và resource được cấp; tác vụ nền còn chịu chính sách scheduling; camera còn chịu trạng thái người dùng và thiết bị. Có capability chỉ mở một cánh cửa kiểm soát, không dành sẵn CPU, pin, mạng hay một thời điểm chạy chắc chắn.

Android không có một file entitlements tương đương iOS để kiểm mọi khả năng. Quyền, component attributes, service types, intent filters, features và hành vi API phối hợp với nhau. Đặt tên chung “capability audit” trong tổ chức không nên xóa khác biệt này.

### 1.4. Đơn vị kiểm là target × artifact stage × channel

Một kết luận cần ít nhất bộ ba:

~~~text
Target:
  Android installed package / module contribution
  iOS host app / share extension / notification extension
Artifact stage:
  built upload artifact / exported artifact / store-delivered build
Channel:
  Google Play / direct APK / TestFlight / App Store / permitted ad hoc
~~~

OS và trạng thái grant là các chiều bổ sung khi chạy thiết bị. Nói “đã kiểm quyền iOS” mà chỉ kiểm host trong archive development sẽ thiếu cả target lẫn stage và channel.

### 1.5. Điều kiện đầu vào được giả định đã xác định

Bài giả định release owner đã biết ứng dụng nào, môi trường nào, kênh nào, signer/team nào được phép và ai duyệt phát hành. Nếu những đầu vào ấy chưa có, kết quả cần ghi **BLOCKED** ở đúng chỗ. Không dùng quyền đọc public metadata để suy ra quyền thay signing assets hoặc quyền publish.

Không cần lấy private key để đọc manifest hay entitlements của một artifact đã ký. Phần lớn kiểm ở đây là kiểm metadata, chữ ký công khai và hành vi của bản cài được cấp phép; tách quyền inspect khỏi quyền ký/phát hành giúp giao nhiệm vụ review rõ hơn.

## 2. Mô hình nhiều lớp của quyền truy cập

### 2.1. Từ nhu cầu đến lần gọi API

Một mô hình khái niệm:

~~~mermaid
flowchart TD
  NEED["Tính năng và mục đích dữ liệu được duyệt"] --> DECL["Khai báo trong artifact cuối"]
  DECL --> SIGN["Chữ ký, profile và resource authorization"]
  SIGN --> CHANNEL["Kênh phân phối và policy liên quan"]
  CHANNEL --> DEVICE["OS, thiết bị, chính sách quản lý"]
  DEVICE --> CONSENT["Trạng thái người dùng cấp hoặc từ chối"]
  CONSENT --> ACCESS["Lần truy cập API có điều kiện"]
  ACCESS --> DATA["Dữ liệu thuộc đúng account và được bảo toàn"]
~~~

Sơ đồ không nói mọi API đi qua đúng mọi lớp. Một số API không cần runtime prompt; một entitlement không nhất thiết có user consent UI; một intent chuyển sang app hệ thống có thể tránh quyền truy cập rộng. Mô hình giúp người kiểm hỏi đúng lớp, không tạo quy tắc kỹ thuật chung cho hai hệ điều hành.

### 2.2. Ba tập hợp hữu ích

Đặt:

~~~text
N = năng lực cần theo tính năng đã được duyệt
D = năng lực được khai báo hoặc claim trong bản phân phối
A = năng lực nền tảng/kênh cho phép trong ngữ cảnh kiểm
G(t) = trạng thái grant/authorization tại thời điểm t
~~~

Mục tiêu review là tìm `N` chưa được triển khai đủ, phần `D` vượt nhu cầu và phần claim không được `A` cho phép. `G(t)` có thể đổi sau cài đặt. Đây là ký hiệu để lập luận, không phải công thức thay được API permission checker hoặc các quy tắc provisioning thực tế.

Một chức năng camera có thể cần `CAMERA` ở Android nếu mở camera bằng API trực tiếp, nhưng một luồng ủy thác chụp qua app khác có yêu cầu khác. Do đó phải dựng `N` từ **cách triển khai thực**, không từ tên nút “Chụp ảnh”.

### 2.3. Sáu loại sai lệch cần phân biệt

| Sai lệch | Ví dụ | Dấu hiệu kiểm |
| --- | --- | --- |
| Thiếu declaration | App gọi camera trực tiếp nhưng package không có quyền cần | Static check kết hợp gọi API |
| Thừa declaration | SDK thêm microphone khi sản phẩm chỉ chụp ảnh | Diff manifest và feature mapping |
| Claim không được authorize | iOS binary claim App Group không được profile cho phép | Signed entitlements vs profile/resource |
| Sai giá trị | Associated Domains chứa domain thử nghiệm | So exact/typed values với release policy |
| Sai target | Host có App Group nhưng share extension thiếu | Kiểm từng executable |
| Không xử lý state | User thu hồi camera, app xóa nháp đang lưu | Runtime negative test và data invariant |

Không sửa sáu loại này bằng cùng một thao tác. Thêm tất cả quyền vào manifest có thể che lỗi thiếu declaration nhưng tăng phần thừa và vẫn không sửa profile hay UX từ chối.

### 2.4. Chữ ký bảo vệ nội dung nào đã được ký

Chữ ký hợp lệ giúp kiểm tính toàn vẹn và danh tính ký theo cơ chế nền tảng; nó không xác nhận nhu cầu nghiệp vụ của mỗi quyền. Nếu quyền đọc danh bạ được đóng gói nhầm rồi ký hợp lệ, chữ ký có thể bảo vệ chính cấu hình nhầm đó.

Vì vậy có hai gate độc lập:

1. Kiểm chữ ký, signer/team và integrity theo kênh.
2. Kiểm nội dung quyền/capability của đúng artifact so với policy.

Sau khi sửa manifest hoặc plist, phải tạo candidate phù hợp quy trình build/sign và gắn lại evidence. Không patch gói đã ký rồi giữ kết luận integrity trước đó.

### 2.5. Cài được, chạy được và được phép truy cập khác nhau

Một ứng dụng có thể cài và mở trang chủ dù camera chưa được cấp. Một extension có thể đóng gói hợp lệ nhưng không mở được App Group do giá trị sai. Một tác vụ nền có thể đăng ký đúng mà chưa được OS cho thời gian chạy. Một API request có thể thành công ở mạng nhưng backend từ chối vì account không có quyền.

Báo cáo nên ghi hành vi quan sát chính xác: `installed`, `launched`, `camera denied handled`, `shared container opened`, `task scheduled`, `task executed`, `server accepted`. Không gom chúng thành một trạng thái “capability OK”.

### 2.6. Bằng chứng âm và bằng chứng dương

**Bằng chứng dương** xác nhận khả năng cần có hoạt động đúng: chụp một ảnh synthetic, lưu nháp rồi mở lại. **Bằng chứng âm** xác nhận khi không có quyền thì không truy cập trái phép và vẫn có đường sử dụng hợp lý: từ chối camera nhưng tiếp tục viết biên bản.

Một capability review chỉ thử “Allow everything” sẽ bỏ qua phần lớn đường phục hồi. Ngược lại, chỉ thử deny mà không thử happy path có thể để một build thiếu capability đi qua vì nó “không crash”. Cần cả hai theo tính năng đang phân phối.

## 3. Dựng hợp đồng quyền trước khi đọc binary

### 3.1. Bối cảnh SurveyPad Mobile

**SurveyPad Mobile** giúp nhân viên kiểm tra hiện trường lập phiếu, chụp ảnh, thêm vị trí lúc người dùng yêu cầu, làm việc offline và đồng bộ khi có mạng. Bản iOS có share extension để nhập một ảnh hoặc tài liệu vào inbox dùng chung. Sản phẩm không ghi âm, không đọc danh bạ, không theo dõi vị trí liên tục và không yêu cầu chạy nền đúng phút.

Tình huống hoàn toàn synthetic; các app IDs, nhóm và miền dưới đây chỉ giúp đọc fixtures. Không dùng chúng để đăng ký tài nguyên hoặc phát hành thật.

### 3.2. Snapshot tính năng được duyệt

| Mã | Tính năng | Quyền/cấu hình phải xem | Giới hạn sản phẩm |
| --- | --- | --- | --- |
| F-CAM | Chụp ảnh trực tiếp bằng SDK camera | Android camera; iOS camera purpose/authorization | Chỉ khi người dùng chọn chụp |
| F-LOC | Gắn vị trí vào phiếu bằng thao tác rõ ràng | Foreground location path và precision states | Không background tracking |
| F-IMPORT | Chọn ảnh/tài liệu có chủ đích | System picker/URI hoặc URL access semantics | Không quét toàn bộ thư viện |
| F-SYNC | Đồng bộ dữ liệu đã lưu | Network, scheduler/config, file access | Không cam kết chạy đúng thời điểm |
| F-NOTIFY | Thông báo trạng thái phiếu | Notification authorization; push setup nếu dùng | Từ chối vẫn xem trạng thái trong app |
| F-SHARE | Nhập từ iOS share extension | Entitlement/App Group ở host và extension | Chỉ trao đổi inbox của ứng dụng |

Thông tin `F-IMPORT` cố ý chưa nói “cần quyền đọc mọi ảnh”. Cách dùng picker có thể thu hẹp truy cập đáng kể; reviewer phải kiểm API đang dùng trước khi chốt permission contract.

### 3.3. Dữ liệu để kiểm bảo toàn

~~~yaml
fixture: surveypad-capability-review
allData: synthetic
previousRelease: "4.2.0"
candidateRelease: "4.3.0-rc1"
accountA: "INSPECTOR-A"
tenantA: "AREA-NORTH"
accountB: "INSPECTOR-B"
tenantB: "AREA-SOUTH"
localReports: 28
pendingOriginalImages: 6
reportId: "SUR-118"
reportRevision: 4
pendingOperationId: "OP-SUR-118-1"
pendingOperationState: "PENDING"
sharedInboxItem: "SHARE-009"
permissionChecksInitially: "NOT_RUN"
~~~

Mỗi bài tập dùng fixture này sẽ nói rõ là độc lập hay cùng timeline. Không cộng số ảnh từ hai lần cài độc lập hoặc suy kết quả thật từ dữ liệu đề bài.

### 3.4. Phân loại required, optional, forbidden

- **Required declaration:** Có trong artifact khi tính năng được phân phối cần nó; vắng là lỗi tĩnh.
- **Required behavior:** Luồng chính hoặc fallback phải hoạt động theo đặc tả; không đồng nghĩa ép người dùng cấp quyền.
- **Optional capability:** Chỉ xuất hiện ở biến thể/kênh đã duyệt; phải có điều kiện và owner.
- **Forbidden:** Không được claim trong candidate đang xét, vì không có nhu cầu hoặc không được phép.
- **Platform-derived:** Giá trị do toolchain/profile tạo cần kiểm theo semantics; không sửa tay để “đúng bảng”.

Ví dụ `F-CAM` yêu cầu declaration phù hợp nhưng user grant camera không phải điều kiện để ứng dụng cho lưu một phiếu chữ. Tách hai loại “required” sẽ tránh một release gate vô tình bắt UX cưỡng ép quyền.

### 3.5. Policy minh họa theo tính năng

~~~yaml
policyId: surveypad-prod-capabilities-v3
android:
  requiredDeclarations:
    - android.permission.INTERNET
    - android.permission.CAMERA
  reviewedByFeature:
    foregroundLocation: "F-LOC; exact permission set depends on implementation"
    notification: "F-NOTIFY; OS and target dependent"
  forbiddenDeclarations:
    - android.permission.RECORD_AUDIO
    - android.permission.READ_CONTACTS
    - android.permission.MANAGE_EXTERNAL_STORAGE
    - android.permission.ACCESS_BACKGROUND_LOCATION
  debug:
    debuggable: false
ios:
  host:
    requiredPurposeKeys:
      - NSCameraUsageDescription
      - NSLocationWhenInUseUsageDescription
    requiredCapabilityReferences:
      - "approved production shared inbox App Group"
    forbiddenBehavior:
      - continuous-background-location
      - microphone-capture
  shareExtension:
    permittedCapabilityReferences:
      - "same approved shared inbox App Group"
    noAutomaticInheritanceFromHost: true
~~~

Đây là cấu trúc học tập, chưa phải policy đầy đủ cho một phiên bản OS cụ thể. Trước khi dùng thật cần hoàn thiện required permission theo target/API, entitlement values, kênh phân phối, target inventory và cách kiểm runtime.

### 3.6. Expected phải độc lập với actual

Không tạo expected bằng cách chép danh sách permission của RC1 rồi so lại RC1. Policy cần xuất phát từ tính năng, kiến trúc và nguồn authorization được duyệt. Mỗi quyền mới phải trả lời được: dùng ở đâu, vì sao cần, có đường hẹp hơn không, ai sở hữu và người dùng từ chối thì ra sao.

Nếu một quyền mới là chủ ý, tạo thay đổi policy có lý do và test. Nếu chưa biết SDK dùng gì, giữ finding mở; đổi policy chỉ để build xanh sẽ làm kiểm tự động mất ý nghĩa.

### 3.7. Trường tối thiểu trên một capability record

~~~text
feature ID and business purpose
platform / target / artifact stage / channel
permission or entitlement or plist key
expected value and data type
required / optional / forbidden / platform-derived
authorization source and reviewer
runtime states to test
fallback and data-preservation invariant
third-party dependency owner
observed value / evidence / status
~~~

Trường `data type` quan trọng: boolean `false`, chuỗi `"false"` và key vắng là ba dữ kiện khác nhau. Trường `stage` ngăn việc so entitlement development trong archive với yêu cầu distribution ở export mà thiếu ngữ cảnh.

## 4. Android: đọc đúng loại quyền và bề mặt được bảo vệ

### 4.1. Permission declaration không phải grant hiện tại

Android phân biệt quyền install-time, runtime và special; đường xin và kiểm tương ứng khác nhau. Với runtime permission, phải kiểm trạng thái khi cần truy cập; không giả định đã được cấp từ một lần chạy trước. [Permissions on Android](https://developer.android.com/guide/topics/permissions/overview)

Trong capability review, tách hai cột:

~~~text
Packaged declaration:
  android.permission.CAMERA present / absent / conditional
Observed device state:
  CAMERA granted / denied / unavailable to observe
~~~

Một cột không suy ra cột kia. App có declaration nhưng user deny là tình trạng hợp lệ cần xử lý; app không có declaration cần thiết là lỗi build/configuration riêng.

### 4.2. Normal, dangerous và signature permissions

| Loại cần nhận diện | Ý nghĩa review | Cạm bẫy |
| --- | --- | --- |
| Normal/install-time | Vẫn phải có mục đích và đúng declaration | “Không hiện prompt” không có nghĩa khỏi review |
| Dangerous/runtime | Có UX request, state và fallback | Declared không đồng nghĩa granted |
| Signature-related | Ràng buộc với danh tính ký và permission definition | Release signer khác debug có thể lộ lỗi tích hợp |
| Special app access | Dùng cơ chế kiểm/ủy quyền riêng | Không dùng một generic permission prompt cho mọi loại |
| Privileged/platform-only | Nhiều trường hợp app bên thứ ba không được cấp | Thêm tên quyền không làm app thành system app |

Bảng là hướng phân loại để tìm tài liệu API của từng quyền. Không dựng thuật toán cấp quyền bằng cách đoán từ hậu tố tên permission. Protection level và hành vi còn có flags, API và chính sách cụ thể.

### 4.3. uses-permission khác permission

~~~xml
<!-- Yêu cầu một quyền đã được định nghĩa. -->
<uses-permission android:name="android.permission.CAMERA" />

<!-- Định nghĩa quyền riêng để bảo vệ một giao diện của ứng dụng. -->
<permission
    android:name="com.example.surveypad.permission.INTERNAL_IMPORT"
    android:protectionLevel="signature" />
~~~

Hai thẻ có chức năng khác. Thẻ định nghĩa quyền riêng không làm chính app được quyền camera, và một `uses-permission` không tự bảo vệ exported provider. Reviewer phải nối declaration với component/API sử dụng thật.

Tên permission riêng trong ví dụ là giả định. Nếu sản phẩm có nhiều ứng dụng ký khác nhau, cần kiểm cả phía định nghĩa và phía gọi, signer thực tế theo kênh và tình huống ứng dụng không được phép gọi.

### 4.4. Exported component cũng thuộc bề mặt capability

Một app có danh sách uses-permission tối thiểu vẫn có thể vô ý cho app khác gọi một receiver/service/provider. Vì vậy review cần xem `android:exported`, component permission, read/write permission của provider và URI grants theo thiết kế.

Cần trả lời:

1. Component này phục vụ app nội bộ, OS hay caller bên ngoài?
2. Nếu external, caller nào được phép và kiểm bằng gì?
3. Input chứa URI, đường dẫn, identifier hay extras nào cần validation?
4. Có đường nào khiến caller dùng quyền của app để đọc/ghi dữ liệu khác không?
5. Từ chối caller có giữ nguyên dữ liệu và tránh log nội dung nhạy cảm không?

Đây là kiểm bề mặt được đóng gói, không thay audit toàn bộ IPC. Nếu một component mới xuất hiện do dependency, finding phải có owner của dependency và test gọi từ ứng dụng thử không được cấp quyền.

### 4.5. uses-feature không phải permission

`uses-feature` mô tả yêu cầu phần cứng/phần mềm có thể ảnh hưởng khả năng được phân phối hoặc cài trên thiết bị. Nó không cấp runtime access. Camera permission và camera feature cần đọc cùng ý định: SurveyPad có cho nhập ảnh khi thiết bị không có camera không?

~~~xml
<!-- Minh họa một sản phẩm cho phép dùng app mà không có camera. -->
<uses-feature
    android:name="android.hardware.camera.any"
    android:required="false" />
~~~

Đặt `required=false` cần đi kèm UX và test thiếu phần cứng; nó không tạo camera trên máy không có. Ngược lại, `required=true` vô ý có thể làm mất cohort thiết bị dù app vẫn có chức năng nhập tay.

### 4.6. Những trường không phải runtime permission nhưng vẫn phải xem

| Trường/bề mặt | Lý do kiểm ở bản phân phối |
| --- | --- |
| `android:debuggable` | Tránh cấu hình debug ngoài ý định release |
| `android:exported` | Xác định khả năng nhận lời gọi bên ngoài |
| Provider URI grants | Phạm vi đọc/ghi tạm thời với dữ liệu |
| `foregroundServiceType` | Khớp loại công việc và điều kiện nền tảng |
| `uses-feature` | Phạm vi thiết bị được hỗ trợ |
| Network security configuration | Quy tắc kết nối của binary release |
| Backup/data extraction settings | Đường dữ liệu ra ngoài sandbox theo thiết kế |
| Package visibility declarations | Nhu cầu quan sát/tra cứu ứng dụng khác |

Không đánh đồng tất cả thành “permission count”. Hai artifacts có cùng số uses-permission vẫn có thể có bề mặt external access rất khác nhau.

### 4.7. Đọc giới hạn API trong declaration

Một khai báo có `maxSdkVersion` hoặc biến thể SDK-specific có thể không áp dụng trên mọi OS. Parser phải giữ điều kiện đó, không chỉ lấy tên quyền thành một tập chuỗi. Ghi cả min/target SDK của artifact và phiên bản OS dùng test.

Ví dụ một quyền cũ được giới hạn để phục vụ thiết bị trước một mốc nền tảng không nên bị báo giống quyền rộng không giới hạn. Ngược lại, việc có `maxSdkVersion` không tự chứng minh feature vẫn hoạt động trên OS mới; cần xác nhận đường API thay thế và hành vi khi update.

## 5. Android: manifest merge và quyền đến từ dependency

### 5.1. File nguồn không phải danh sách quyền cuối cùng

Manifest của app, source set theo variant và thư viện được hợp nhất khi build. Một quyền không có trong `src/main/AndroidManifest.xml` vẫn có thể xuất hiện trong binary vì thư viện hoặc cấu hình variant. Android Studio có Merged Manifest view và merger report để truy nguồn đóng góp. [Manage manifest files](https://developer.android.com/build/manage-manifests)

Reviewer cần hai hiện vật khác vai trò:

~~~text
Merged manifest / merger report:
  Giải thích giá trị đến từ đâu và vì sao thắng khi merge.
Packaged manifest in final AAB/APK:
  Chứng minh bản phân phối thực sự chứa giá trị nào.
~~~

Nếu hai nguồn khác nhau, kiểm có đang nhìn cùng variant, cùng build job và cùng artifact hash không. Một report của build vừa chạy không giải thích một APK cũ lấy từ cache theo tên file cố định.

### 5.2. Bảng truy nguồn quyền

| Permission/component | Có ở RC trước? | Có ở RC mới? | Nguồn đóng góp | Feature owner | Quyết định |
| --- | --- | --- | --- | --- | --- |
| `CAMERA` | Có | Có | App main manifest | F-CAM | Giữ, kiểm runtime |
| `RECORD_AUDIO` | Không | Có | SDK annotation giả định | Chưa có | Finding quyền thừa |
| `READ_CONTACTS` | Không | Không | Không có | Không áp dụng | Không tạo finding |
| Exported diagnostic receiver | Không | Có | SDK support giả định | Release/SDK owner | Review caller boundary |
| Camera feature required | Không | Có | Flavor override giả định | Mobile owner | Review thiết bị bị loại |

Dữ liệu bảng là ví dụ lỗi có chủ ý, không phải kết quả scan SurveyPad thật. Cột nguồn cần dẫn tới file/dependency/version và merger evidence; tên “library” quá chung sẽ khó sửa khi dự án có nhiều SDK.

### 5.3. Tình huống SDK thêm microphone

Nhóm nâng SDK ghi chú từ phiên bản giả `2.1` sang `2.2`. SDK mới hỗ trợ voice note và khai báo `RECORD_AUDIO` trong manifest thư viện. SurveyPad chỉ bật annotation bằng chữ nên không dùng voice note. Merge thành công, ký thành công, app vẫn mở được; permission diff là nơi phát hiện thay đổi.

Cách điều tra hợp lý:

1. Xác nhận quyền có trong final APK/AAB, không chỉ trong một dependency cache.
2. Truy declaration qua merger report đến SDK/version đã lock.
3. Kiểm SDK có API/config/module để loại voice feature và declaration tương ứng không.
4. Kiểm code SDK có tự gọi audio APIs hoặc khởi tạo recording path không.
5. Chọn phiên bản/module/cấu hình được hỗ trợ, hoặc loại declaration có kiểm soát.
6. Build lại candidate, inspect binary và thử annotation/chụp ảnh/deny paths liên quan.
7. Ghi lý do quyền bị loại và owner theo dõi khi SDK nâng tiếp.

Không kết luận “an toàn vì app không gọi prompt” nếu vẫn chưa hiểu SDK thực thi gì. Quyền thừa là cấu hình cần giải thích dù chưa quan sát thấy truy cập dữ liệu.

### 5.4. Dùng merge rule có chủ đích

Ví dụ sau minh họa cách yêu cầu loại một declaration đến từ manifest thấp ưu tiên hơn:

~~~xml
<manifest
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:tools="http://schemas.android.com/tools">

    <!-- Chỉ dùng sau khi xác nhận không có feature nào cần microphone. -->
    <uses-permission
        android:name="android.permission.RECORD_AUDIO"
        tools:node="remove" />

</manifest>
~~~

Đây là excerpt dành cho ứng dụng đã xác nhận scope; không phải lời khuyên xóa mọi quyền dependency. Merge rule phải được kiểm trong packaged manifest và test code path. Nếu SDK vẫn thực thi microphone, loại declaration có thể biến quyền thừa thành crash hoặc lỗi runtime; sửa cấu hình/SDK là phần không thể bỏ.

### 5.5. Quyền bị thêm không luôn do thư viện trực tiếp

Một dependency bậc hai, plugin build, generated manifest hoặc flavor dành cho đối tác có thể là nguồn. Cần xem dependency graph và build provenance trong workflow thực tế được phép; không đoán dựa vào tên package của SDK xuất hiện trên crash stack.

Nếu plugin thêm service để xử lý push, reviewer phải xem cả permissions, exported state, receiver/action và runtime behavior. Một diff chỉ lấy các dòng chứa `uses-permission` có thể bỏ phần nguy hiểm nhất của thay đổi.

### 5.6. Không dùng permission removal như biện pháp thu hồi grant đang cài

Loại một declaration khỏi phiên bản mới là thay đổi package metadata. Tác động đến grants, app data và behavior phải kiểm qua update trên OS mục tiêu. Không dùng kết quả fresh install để suy rằng mọi thiết bị đã cài cũ lập tức ở cùng trạng thái.

Kịch bản update cần ghi:

~~~text
Before:
  Old release installed, relevant grant state recorded.
  Existing files/drafts/outbox present.
During:
  Update through intended distribution channel.
After:
  Packaged declarations changed as expected.
  Actual authorization state observed, not assumed.
  No remaining API path requires removed capability.
  User data survives and fallback remains usable.
~~~

Nếu quyền bị bỏ vì feature bị tắt, dữ liệu do feature từng tạo cần retention/migration riêng. Không xóa ảnh, tệp hay bản ghi đang chờ đồng bộ chỉ vì declaration không còn.

### 5.7. Các diff cần review ngoài thêm/xóa tên quyền

| Thay đổi | Vì sao có ý nghĩa |
| --- | --- |
| Cùng tên quyền nhưng mất `maxSdkVersion` | Có thể mở rộng phạm vi OS được request |
| Component `exported` đổi false → true | Mở bề mặt caller bên ngoài |
| Provider thêm write permission hoặc bỏ permission | Thay quyền ghi/đọc liên ứng dụng |
| Service type thêm `location` | Thêm mục đích công việc nền cần giải thích |
| Feature `required` đổi false → true | Có thể loại thiết bị khỏi phạm vi hỗ trợ |
| Intent filter nhận thêm action/host | Có thêm đường gọi hoặc dữ liệu vào |
| Network config cho phép ngoại lệ mới | Thay chính sách kết nối của bản release |
| Backup/data rule thay phạm vi | Ảnh hưởng dữ liệu được đưa vào backup/transfer |

Diff cần giữ cấu trúc và điều kiện; so văn bản thuần hữu ích cho review nhưng chưa đủ để quyết định semantics.

## 6. Android: kiểm AAB, APK và bản thực sự được cài

### 6.1. Đặt tên mỗi bước kiểm theo artifact

Một pipeline Play có thể tạo AAB upload và nhiều APK cho thiết bị. Một APK do `bundletool` tạo ở máy kiểm thử có thể dùng signer thử nghiệm khác với APK Play phân phối. Không gọi cả ba là “bản release” trong evidence mà không nêu stage.

~~~text
AAB_UPLOAD:
  final bundle signed for upload, module manifests inspected
LOCAL_APK_SET:
  generated from bundle for selected device/config, signer recorded
PLAY_DELIVERED:
  installed through authorized test track, app signer recorded
DIRECT_APK:
  actual APK intended for direct distribution, signer recorded
~~~

Bộ tên này là quy ước học tập. Tổ chức có thể dùng tên khác miễn report không làm mất ranh giới upload và installed artifact.

### 6.2. Công cụ chỉ đọc cho APK

`apkanalyzer` có các lệnh đọc manifest, permissions, debuggable và target SDK của APK. Dùng bản SDK command-line tools đã pin và kiểm cú pháp với phiên bản thực. [apkanalyzer](https://developer.android.com/tools/apkanalyzer)

~~~bash
# Illustrative read-only inspection; paths point to authorized APKs.
apkanalyzer manifest permissions "surveypad-production.apk"
apkanalyzer manifest print "surveypad-production.apk"
apkanalyzer manifest debuggable "surveypad-production.apk"
apkanalyzer manifest target-sdk "surveypad-production.apk"
~~~

Danh sách permission là điểm bắt đầu. `manifest print` giúp xem điều kiện SDK, components và features mà một output chỉ chứa tên quyền không thể hiện đủ. Lưu output chọn lọc theo nhu cầu; không đổ toàn bộ cấu hình nội bộ vào log công khai.

### 6.3. Kiểm chữ ký là bước riêng

~~~bash
# APK only. This does not inspect an AAB's runtime permissions.
apksigner verify --verbose --print-certs "surveypad-production.apk"
~~~

Kết quả verify và certificate metadata phải gắn với hash của cùng tệp APK đã inspect manifest. Công cụ không đánh giá mỗi quyền có cần cho sản phẩm không. Việc sửa APK sau khi ký làm mất tính hợp lệ của chữ ký tương ứng. [apksigner](https://developer.android.com/tools/apksigner)

Ví dụ report tối thiểu:

~~~yaml
artifactRole: DIRECT_APK
artifactSha256: "MEASURE_FROM_EXACT_FILE"
signatureCheck: NOT_RUN
signerRole: "approved direct distribution signer"
permissionExtraction: NOT_RUN
componentExtraction: NOT_RUN
capabilityPolicy: surveypad-prod-capabilities-v3
comparison: NOT_RUN
~~~

Không điền hash mẫu vào báo cáo thật. Hash là cầu nối bằng chứng, không phải chứng nhận an toàn hoặc bằng chứng artifact đã đến thiết bị.

### 6.4. Đọc manifest của AAB theo module

Ví dụ minh họa với `bundletool` tương thích:

~~~bash
# Read the base module manifest from the final upload bundle.
bundletool dump manifest \
  --bundle="surveypad-production.aab" \
  --module=base
~~~

Nếu có feature modules, lập inventory tên module và kiểm các manifest đóng góp liên quan. Không assume `base` đại diện mọi module trong một sản phẩm có dynamic delivery. Tập quyền người dùng gặp phải phụ thuộc cách đóng gói/delivery và quy tắc nền tảng; cần xác minh bằng APK set và device path thực.

AAB không được cài trực tiếp như APK. `bundletool` có thể tạo APK set để thử phân phối; nếu không chỉ định signing information trong luồng tạo APK, công cụ có thể dùng debug key. Vì vậy kết quả local install không tự đại diện danh tính bản do Play ký. [bundletool](https://developer.android.com/tools/bundletool)

### 6.5. Bốn bước kiểm khi có dynamic feature

1. **Inventory:** Liệt kê base và feature modules nằm trong candidate, chế độ delivery dự kiến và tính năng nhận chúng.
2. **Static:** Trích manifest của từng module; xem quyền, feature và component mới mà module mang vào.
3. **Delivery:** Tạo/cài hoặc phân phối bộ APK đúng thiết bị, đúng module condition theo công cụ/kênh được hỗ trợ.
4. **Runtime:** Thử trước khi feature có mặt, sau khi tải feature và khi quyền liên quan bị từ chối/thu hồi.

Không gắn PASS cho feature chưa bao giờ được delivery tới thiết bị kiểm. Nếu chỉ dùng universal APK, ghi giới hạn rằng đường dynamic delivery chưa được chứng minh.

### 6.6. Hash và tool failures phải được ghi nhận

Một extractor trả exit code khác 0, output rỗng hoặc manifest parse lỗi phải tạo `BLOCKED/ERROR`, không thành danh sách permission rỗng hợp lệ. File có đúng đuôi `.apk` cũng chưa chắc là APK đọc được.

~~~text
if extraction failed:
  status = BLOCKED
  reason = tool_error_or_unsupported_artifact
  keep tool version + sanitized error + artifact hash
else if parsed permission set is empty:
  status = compare_against_policy
  # Empty may be legitimate for some apps; not for every feature set.
~~~

Tách `empty` với `unknown` tránh một lỗi parser làm candidate có vẻ “không có quyền thừa”.

### 6.7. Bản cài là nguồn runtime bổ sung

Trong môi trường thiết bị được phép, metadata package, trạng thái permissions và app operations có thể hỗ trợ chẩn đoán. Một số output `adb shell dumpsys package` hoặc appops phụ thuộc OS/OEM và có nhiều trạng thái/flags; không viết parser dựa trên một dòng máy đơn lẻ rồi áp cho mọi phiên bản.

~~~bash
# Diagnostic only, on a test device and authorized package.
adb shell dumpsys package com.example.surveypad
~~~

Không dùng lệnh grant hàng loạt hoặc cài với auto-grant làm bước mặc định cho permission UX test. Nếu một test khác cần pre-granted state, ghi rõ setup đó để không vô tình tuyên bố đã kiểm luồng xin quyền người dùng.

### 6.8. Expected output có phạm vi

Một kết quả tốt có thể viết:

~~~text
APK A, SHA H, SDK tools T:
  permissions extracted successfully;
  CAMERA present; RECORD_AUDIO absent;
  debuggable=false;
  exported components match approved map;
  static policy comparison PASS.

Device Android OS X, channel Y:
  user denied camera;
  text report saved; no camera capture attempted;
  existing six original images retained;
  denial UX test PASS within this scope.
~~~

Không rút gọn thành “quyền Android đã PASS” nếu location, import, notification và update scenarios chưa chạy. Scope rõ giúp release owner quyết định phần còn thiếu.

## 7. Android: kiểm điều kiện chạy, deny và revoke ở bản release

### 7.1. Từ chối là một trạng thái được hỗ trợ

SurveyPad cần cho lưu phiếu không có ảnh khi user từ chối camera. Kiểm candidate thực tế bằng quy trình:

1. Fresh install trên OS thuộc phạm vi hỗ trợ, chưa cấp camera.
2. Mở một phiếu synthetic và chọn chụp ảnh.
3. Từ chối ở UI hệ thống theo trạng thái có thể tạo trên OS đó.
4. Xác nhận app không crash, không lặp prompt cưỡng ép và giải thích đường tiếp tục.
5. Lưu phiếu chữ, kill/relaunch và kiểm phiếu còn.
6. Trở lại chụp theo hành động mới của người dùng; request/rationale/settings path phải phù hợp trạng thái thực.

Nút “không cấp” không phải lỗi người dùng. Lỗi phát hành là app làm mất phiếu, khóa mọi tính năng không liên quan hoặc báo permission granted trong khi API bị từ chối.

### 7.2. Không giữ một boolean permission vĩnh viễn

~~~kotlin
// Simplified access guard, not a complete permission-request implementation.
fun canUseCamera(context: android.content.Context): Boolean =
    androidx.core.content.ContextCompat.checkSelfPermission(
        context,
        android.Manifest.permission.CAMERA
    ) == android.content.pm.PackageManager.PERMISSION_GRANTED
~~~

Kiểm trước truy cập cần đi cùng xử lý lỗi API và lifecycle. Giữa lúc kiểm và lúc mở camera, trạng thái hoặc tài nguyên có thể đổi. Một boolean cache từ onboarding không đủ; một kết quả check cũng không loại trừ camera đang bị thiết bị/policy khóa hoặc đang không khả dụng.

Đoạn code không xử lý request callback, rationale hay account state. Nó minh họa guard tại điểm dùng; dự án thật cần API lifecycle phù hợp và test khi Activity bị tái tạo.

### 7.3. Thu hồi trong Settings rồi quay lại

Timeline độc lập:

~~~text
T0: Candidate installed, camera granted.
T1: User creates report SUR-118 and saves draft.
T2: App goes background; user revokes camera in system Settings.
T3: User returns to app or OS restarts process as applicable.
T4: User selects Capture again.
~~~

Expected: trạng thái được đọc lại, UI cho phép xử lý phù hợp và draft không mất. Test không đòi mọi OS phải giữ nguyên process sau thay đổi grant; cần kiểm cả đường process còn và đường cold start khi có thể tái hiện.

### 7.4. Location có nhiều mức chấp thuận

Sản phẩm chỉ gắn vị trí khi user chọn, nên review phải kiểm permission set và luồng foreground đúng cách triển khai. Nếu OS cho precision choice, vị trí gần đúng là một trạng thái nghiệp vụ cần xử lý: ghi độ chính xác/giới hạn hoặc cho nhập tay theo đặc tả, không tự coi có grant là có tọa độ chính xác.

Các trạng thái nên xét theo OS thực:

| State | Kỳ vọng cho SurveyPad |
| --- | --- |
| Location denied | Phiếu vẫn lưu; user có thể bỏ vị trí/nhập thông tin hợp lệ |
| Approximate/coarse access | Không gắn nhãn “GPS chính xác” nếu chưa đạt |
| Precise available | Chỉ đọc khi thao tác tính năng cần |
| Device location service disabled | Phân biệt với thiếu app permission |
| Grant changes while app background | Recheck, không gửi lại vị trí cũ như mới |
| App not foreground | Không ngầm bắt đầu theo dõi liên tục |

Không thêm background location chỉ để giảm số nhánh UI. Đây là thay đổi mục đích dữ liệu, capability contract và nghĩa vụ kiểm khác.

### 7.5. Special permission không đi theo generic runtime request

Quyền đặc biệt có API kiểm và đường Settings riêng; khi user quay về cần đọc lại trạng thái. Mỗi loại còn có điều kiện sử dụng/chính sách riêng. [Request special permissions](https://developer.android.com/training/permissions/requesting-special)

SurveyPad không cần exact alarms, overlay hoặc all-files access trong fixture. Nếu SDK thêm một declaration thuộc nhóm này, reviewer không chỉ thêm test “Allow” mà phải hỏi vì sao sản phẩm cần năng lực đó và có phương án hẹp hơn không.

Một app quản lý file hoặc đồng hồ báo thức có hợp đồng khác; không suy “luôn cấm” cho mọi loại sản phẩm từ policy của SurveyPad.

### 7.6. Foreground service là tổ hợp điều kiện

Với các target/API áp dụng, foreground service cần loại service, declaration/permission tương ứng và có thể cần runtime prerequisite. Nền tảng còn hạn chế khởi chạy tùy ngữ cảnh. Kiểm theo đúng loại công việc và OS/target, không chỉ có `FOREGROUND_SERVICE` là đủ. [Declare foreground services and request permissions](https://developer.android.com/develop/background-work/services/fgs/declare)

Đối với candidate có FGS, lập record:

~~~yaml
service: "fully qualified component"
workPurpose: "approved user-visible task"
manifestServiceTypes: "observed set"
baseAndTypePermissions: "observed set"
runtimePrerequisites: "API-specific checks"
startContext: "foreground / background / permitted exception"
stopBehavior: "completion, cancellation, timeout handling"
testStatus: NOT_RUN
~~~

Nếu chỉ cần đồng bộ bền vững có thể trì hoãn, đánh giá API scheduler phù hợp trước khi biến mọi upload thành FGS. Chọn FGS chỉ vì bản debug chạy ổn sẽ bỏ qua restriction của bản target mới và kênh phân phối.

### 7.7. Notification permission và kết quả công việc

Nếu notification bị từ chối, app cần phân biệt “không hiển thị thông báo” với “đồng bộ không thành công”. UI trong app phải đọc trạng thái bền vững của operation, không dùng việc banner xuất hiện làm ACK.

Với fixture `OP-SUR-118-1`:

1. User từ chối notification theo OS/target áp dụng.
2. Operation vẫn nằm trong outbox cho đến kết quả server hợp lệ.
3. Khi được chạy, sync cập nhật state theo protocol hiện có.
4. Người dùng mở app thấy trạng thái đúng mà không cần banner.
5. Retry giữ operation ID và owner, không tạo phiếu trùng để “báo lại”.

Điều này kiểm ranh giới permission ↔ nghiệp vụ. Nó không yêu cầu OS phải chạy nền ngay khi user từ chối hoặc cấp notification.

### 7.8. Không tự động sửa state thiết bị trong bài kiểm

Một test thất bại vì denied phải được ghi nhận trước khi đổi setup. Tự cấp quyền bằng shell rồi chụp màn hình app hoạt động sẽ xóa điều kiện cần kiểm. Nếu cần thử cả grant và deny, tạo các ca độc lập, ghi thao tác setup và reset theo policy test device.

Không dùng production users làm cohort thử permission revocation. Dữ liệu synthetic, tài khoản test và cách phục hồi thiết bị phải được chuẩn bị trước để quan sát lỗi mà không gây mất việc đang làm của người dùng thật.

## 8. iOS: capability, entitlement và cấu hình đi kèm

### 8.1. Năm khái niệm dễ bị nhập làm một

| Khái niệm | Nằm ở đâu thường gặp? | Vai trò chính |
| --- | --- | --- |
| Capability setting | Xcode/Developer resource | Cấu hình tính năng và tài nguyên theo workflow |
| Signed entitlement | Code signature của executable | Claim quyền dùng dịch vụ/công nghệ |
| Provisioning authorization | Profile và tài nguyên được cấp theo channel | Cho phép các claims có ràng buộc |
| Purpose/usage description | Info.plist và localization | Giải thích truy cập tài nguyên được bảo vệ |
| Runtime authorization | OS settings/API state | Quyết định truy cập tại lần chạy |

Privacy manifest và khai báo cửa hàng là các lớp công bố/đáp ứng yêu cầu khác, được xem riêng ở phần sau. Một purpose string đúng không tự tạo entitlement; một entitlement đúng không tự thay user consent.

### 8.2. Không phải mọi capability là một key entitlement

Xcode có thể điều chỉnh nhiều nơi khi bật một capability: entitlements, Info.plist, resource registration hoặc build configuration. Ví dụ Background Modes có thể tạo giá trị `UIBackgroundModes` trong Info.plist; không tìm được một entitlement tên “Background Modes” không đủ để báo thiếu. [UIBackgroundModes](https://developer.apple.com/documentation/bundleresources/information-property-list/uibackgroundmodes)

Reviewer nên lập mapping feature → các hiện vật liên quan, rồi inspect chúng. Checklist chỉ liệt kê tên trong Signing & Capabilities dễ bỏ những giá trị tồn tại trong file sau khi capability đã tắt hoặc bị cấu hình bằng build setting khác.

### 8.3. File .entitlements nguồn không phải claim cuối cùng

Build/signing có thể resolve biến, thêm giá trị từ provisioning hoặc dùng entitlements file khác theo configuration. Kiểm file nguồn giúp tìm intent; kiểm chữ ký của `.app`/`.appex` cho thấy claim đóng gói ở giai đoạn đó.

~~~text
Target build settings:
  CODE_SIGN_ENTITLEMENTS -> selected source file, if any
Build/provisioning:
  resolved substitutions + platform-signing workflow
Signed executable:
  actual entitlements claimed in code signature
~~~

Không dùng tên file `Production.entitlements` làm bằng chứng giá trị production. Cũng không yêu cầu một entitlement phải có trong source nếu toolchain/profile tạo nó đúng theo workflow.

### 8.4. Claims của host không tự truyền cho extension

Host và share extension là các executable targets riêng. Để cùng dùng shared inbox App Group theo thiết kế, mỗi bên cần claim/authorization phù hợp. App Group ở host không làm extension có quyền qua quan hệ embedding.

Trong SurveyPad:

~~~text
Host app:
  capture camera in foreground
  read/write shared inbox after authorized import
Share extension:
  receive selected item from extension context
  stage item into authorized shared inbox
Neither:
  capture microphone or scan every photo automatically
~~~

Không copy nguyên host entitlement file cho extension. Copy có thể đưa thêm capability không dùng, trong khi vẫn thiếu extension-specific configuration.

### 8.5. Giá trị entitlement phải đúng scope

Một key có thể tồn tại nhưng giá trị sai. App Group staging trong host production là ví dụ; `aps-environment` ở stage đang xét phải phù hợp workflow; Associated Domains phải gắn đúng miền/tính năng được duyệt. Không chỉ kiểm “có key”.

Policy nên diễn đạt comparator:

~~~yaml
comparisonKinds:
  boolean: "typed true/false rule"
  exactString: "exact expected value"
  unorderedArray: "compare members under explicit set semantics"
  profileAuthorization: "platform-specific allowance, not raw equality"
  forbiddenKey: "absent or explicitly disallowed value per rule"
  channelDerived: "validated from stage and authorized distribution path"
~~~

Không mặc định mọi array là tập hợp hoặc mọi entitlement có semantics giống nhau. Với key chưa được policy hỗ trợ, giữ `UNKNOWN` để reviewer kiểm tài liệu, không tự dùng wildcard rộng.

### 8.6. Phân phối yêu cầu bộ capability tối thiểu

Apple hướng dẫn chỉ giữ entitlements cần dùng và kiểm tại nhiều giai đoạn để tìm sai lệch. Nếu tắt capability, cần kiểm file và artifact xem những giá trị liên quan có còn sót không. [Diagnosing Issues with Entitlements](https://developer.apple.com/documentation/bundleresources/diagnosing-issues-with-entitlements)

Đối với release review, “tối thiểu” không có nghĩa xóa capability đang bảo vệ dữ liệu cũ mà chưa kiểm ảnh hưởng. Cần hiểu feature dependencies, dữ liệu/Keychain/App Group của bản đã cài và kế hoạch update trước khi chốt thay đổi.

## 9. iOS: đối chiếu entitlements với provisioning và tài nguyên được cấp

### 9.1. Profile là authorization, không phải bản sao claims

Provisioning profile có dữ liệu cho phép app claim các entitlements trong phạm vi nhất định. Entitlements trong profile không bắt buộc giống nguyên văn bộ entitlements của binary: profile có thể cho nhiều giá trị hơn app thực sự claim và một số giá trị được cho phép theo wildcard có semantics riêng. [TN3125 — Inside Code Signing: Provisioning Profiles](https://developer.apple.com/documentation/technotes/tn3125-inside-code-signing-provisioning-profiles)

Ví dụ học tập:

~~~text
Profile authorization:
  keychain-access-groups allows PREFIX.*
Signed host claim:
  keychain-access-groups contains PREFIX.com.example.surveypad

Question:
  Is this concrete claim authorized under that profile's rule?
Wrong question:
  Are the two XML strings identical byte for byte?
~~~

Fixture không phải profile Apple đã cấp và `PREFIX` không phải prefix thật. Khi kiểm sản phẩm, đọc prefix/authorization từ resource được cấp, không tự nối từ tên team hiển thị.

### 9.2. Ba phép đối chiếu riêng

| Phép kiểm | So gì? | Thất bại điển hình |
| --- | --- | --- |
| Product intent | Claims/config vs required/forbidden policy | Có capability không dùng hoặc thiếu capability cần |
| Platform authorization | Claims vs profile/developer resource theo stage | Claim không được cấp hoặc giá trị ngoài phạm vi |
| Runtime behavior | Actual access vs user/system state và expected behavior | Có claim nhưng không xử lý denied/unavailable |

Một claim được profile cho phép vẫn có thể bị product policy cấm. Ví dụ team sở hữu nhiều App Groups, profile hợp lệ nhưng candidate claim thêm nhóm dữ liệu một sản phẩm khác. Platform authorization không thay nguyên tắc chỉ cấp quyền cần thiết của sản phẩm.

### 9.3. Đọc profile theo channel và thời điểm

Khi profile hiện diện ở stage cần kiểm, thu ít nhất:

~~~text
profile identifier / name as reference, not sole authority
team and App ID prefix information
application identifier allowance
entitlement allowance relevant to shipped features
certificate linkage as applicable
creation / expiration and relevant validity context
device constraints when the channel uses them
distribution-related properties interpreted with platform documentation
~~~

Không phân loại profile chỉ từ chuỗi tên chứa “AppStore” hoặc “AdHoc”. Tên do người quản lý đặt có thể cũ hoặc sai; cần metadata và evidence của workflow export/distribution.

Nếu profile hết hạn trong một kênh cần profile hợp lệ, đây là blocker riêng với entitlement mismatch. Thay giá trị entitlement trong source không chữa expiry; renew profile sai App ID cũng không chữa claim scope.

### 9.4. Profile cho phép rộng không bắt app dùng rộng

Giả sử authorization cho phép nhiều Keychain access groups theo prefix. SurveyPad chỉ cần một group hiện hữu và một shared group đã duyệt. Policy của sản phẩm vẫn giới hạn vào các values ấy. Không copy toàn bộ allowance vào binary vì “profile cho phép”.

Điều đó giúp giảm liên kết ngoài ý định giữa các app trong cùng tổ chức. Một team có quyền tạo tài nguyên không có nghĩa mọi ứng dụng của team nên truy cập mọi tài nguyên ấy.

### 9.5. Key vắng, false và true

Một comparator kiểu boolean cần giữ đủ ba trạng thái:

~~~text
ABSENT: key not present in the inspected entitlement dictionary
FALSE: key present with Boolean false
TRUE: key present with Boolean true
INVALID_TYPE: key present but not Boolean where Boolean is required
~~~

Chính sách phải quyết định trạng thái nào hợp lệ cho **từng entitlement và distribution stage**. Không chuyển `ABSENT` thành `FALSE` cho mọi key trước khi so, vì như vậy có thể che việc extractor đọc sai file hoặc key bắt buộc bị thiếu.

Với `get-task-allow`, bản phân phối không nên có khả năng debug ngoài ý định. Review theo output thật và workflow của kênh; không sửa tay key này trong `.entitlements` chỉ để lệnh validator trả PASS nếu signing/export đang dùng development profile.

### 9.6. Array và wildcard cần comparator có giới hạn

Một thuật toán quá đơn giản:

~~~text
for every string in signed entitlements:
  accept if any profile string is a general glob match
~~~

Cách này nguy hiểm vì không phải entitlement nào cũng cho wildcard hoặc dùng cùng grammar. Nó còn bỏ type, prefix và các giới hạn theo channel.

Thiết kế tốt hơn:

1. Xác định key có comparator đã được review cho platform/version hay chưa.
2. Parse plist thành kiểu dữ liệu thật, giữ dictionary/array/boolean/string.
3. Kiểm intent policy trước: values được phép cụ thể của release.
4. Kiểm authorization bằng logic riêng cho key, dùng tài liệu nền tảng làm oracle.
5. Nếu key mới hoặc rule chưa hỗ trợ, trả `UNKNOWN_REQUIRES_REVIEW`.
6. Không tự downgrade UNKNOWN thành warning để publish.

Đây là mô hình validator; xây engine provisioning tổng quát đúng mọi Apple platform vượt phạm vi một script string matching ngắn.

### 9.7. Capability cần phê duyệt riêng

Một số capabilities/entitlements cần yêu cầu hoặc phê duyệt đặc biệt; việc thêm key vào source không tự cấp quyền. Nếu App ID/managed capability chưa được Apple authorize, reviewer phải ghi trạng thái account resource và người chịu trách nhiệm theo đúng workflow.

Thông tin cần có:

~~~yaml
capability: "restricted-or-managed-feature"
productPurpose: "specific approved use case"
authorizationReference: "provider record or approved response"
authorizedTeamAndApp: "verified resource reference"
allowedTargetsAndChannels: "explicit scope"
artifactClaim: "observed typed value or UNKNOWN"
status: BLOCKED_UNTIL_VERIFIED
~~~

Không thêm capability “dự phòng” vào mọi target. Nếu chỉ một extension dùng, chỉ cấp và test trong phạm vi cần thiết, theo quy tắc nền tảng.

### 9.8. Automatic signing vẫn cần evidence

Khi Xcode hoặc dịch vụ build quản signing, profile có thể được tạo/chọn tự động. Reviewer vẫn cần biết tài nguyên nào đã được chọn, claim cuối ra sao và export method là gì. Không đòi xuất private key để đáp ứng kiểm này.

Nếu không có profile ở artifact stage đang đọc, xác định stage ấy có bắt buộc nhúng profile không. Dùng provenance và developer/store resource evidence được quy trình chấp nhận khi thích hợp. Thiếu một file không bắt buộc khác với thiếu mọi bằng chứng authorization.

### 9.9. Khi thay profile mà không đổi code

Một profile mới có thể thay allowance, device membership hoặc certificate linkage dù source commit giữ nguyên. Đó vẫn là thay đổi đầu vào ký. Cần tạo artifact/evidence đúng stage mới và kiểm phần chịu ảnh hưởng; không giữ trạng thái QA theo mỗi Git SHA như thể signing metadata không quan trọng.

Ngược lại, certificate renewal đúng workflow không bắt buộc đổi toàn bộ capability values. Reviewer phải thấy diff thực tế; không cố thêm thay đổi App Group/Keychain vì “đang sửa signing cho tiện”.

## 10. iOS: inspect archive, export và từng executable

### 10.1. Chốt inventory trước khi chạy lệnh

Ví dụ cấu trúc phục vụ bài học:

~~~text
SurveyPad.xcarchive/
  Products/
    Applications/
      SurveyPad.app/
        Info.plist
        embedded.mobileprovision       # if present at this stage
        PlugIns/
          SurveyShare.appex/
            Info.plist
            embedded.mobileprovision   # if present at this stage
        Frameworks/
          ExampleSDK.framework/
~~~

Inventory phải đến từ artifact đang kiểm và mapping targets được duyệt. Framework/resource bundle không tự trở thành extension với profile giống host; từng loại bundle cần cách kiểm packaging/signing phù hợp.

### 10.2. Kiểm chữ ký riêng với kiểm claims

Các lệnh sau chỉ minh họa trên macOS có công cụ tương ứng và `.app` được phép inspect:

~~~bash
codesign --verify --strict --verbose=2 \
  "SurveyPad.app"

codesign --display --verbose=4 \
  "SurveyPad.app"

codesign --display --entitlements - --xml \
  "SurveyPad.app"
~~~

Lệnh verify trả lời phần integrity/signature theo công cụ và ngữ cảnh ấy; display giúp đọc metadata/claims. Không dùng một exit code 0 để kết luận profile/cửa hàng/runtime đều hợp lệ. Ghi phiên bản macOS/Xcode và giữ diagnostics đã lọc khi cần.

### 10.3. Xuất entitlements thành dữ liệu có cấu trúc

Một quy trình có thể trích XML, parse plist và so typed values. Cú pháp output cần tương thích phiên bản `codesign`; kiểm hỗ trợ `--xml` trong toolchain đã chọn trước khi đưa vào CI.

~~~bash
# Illustrative extraction. Validate command status before parsing its output.
codesign --display --entitlements - --xml \
  "SurveyPad.app" > "host-entitlements.plist"

plutil -lint "host-entitlements.plist"
plutil -p "host-entitlements.plist"
~~~

Trong CI thật, kiểm exit status từng lệnh và không parse file cũ nếu extraction thất bại. Dùng thư mục tạm thuộc job hiện tại, đặt tên target/stage rõ và tránh dùng shared filename từ job song song.

### 10.4. Đọc provisioning khi hiện diện

~~~bash
security cms -D \
  -i "SurveyPad.app/embedded.mobileprovision" \
  -o "host-profile.plist"

plutil -lint "host-profile.plist"
~~~

Sau khi decode, chọn các fields đủ cho authorization comparison. Profile có thể chứa identifiers thiết bị và metadata tổ chức; không public toàn bộ output chỉ để chứng minh đã chạy lệnh. Bản ghi evidence có quyền đọc/retention phù hợp sẽ hữu ích hơn ảnh chụp terminal dài.

Không dùng `security cms -D` như công cụ đọc code-sign entitlements của executable. Profile payload và binary claims là hai nguồn cần đặt cạnh nhau.

### 10.5. Lặp cho extension bằng record riêng

~~~bash
codesign --verify --strict --verbose=2 \
  "SurveyPad.app/PlugIns/SurveyShare.appex"

codesign --display --entitlements - --xml \
  "SurveyPad.app/PlugIns/SurveyShare.appex"

plutil -p \
  "SurveyPad.app/PlugIns/SurveyShare.appex/Info.plist"
~~~

Mỗi target có record `path`, executable kind, entitlements, profile evidence khi có, expected capabilities và actual result. Nếu chỉ host được trích thành công còn extension lỗi parse, report phải thể hiện extension BLOCKED; không trả host PASS cho toàn IPA.

### 10.6. Không dùng deep verification làm toàn bộ inventory

Một chế độ kiểm đệ quy của công cụ có thể hữu ích trong một số trường hợp, nhưng không thay mapping targets và policy per target. Reviewer cần thấy extension nào cần App Group, framework nào chỉ cần signature, và target nào có purpose strings liên quan.

Điều kiện đầy đủ là **các thành phần dự kiến và thực tế đều được giải thích**. Một target lạ xuất hiện trong archive là finding inventory, dù ký hợp lệ. Một target được policy yêu cầu nhưng vắng cũng là finding, dù verify trên host vẫn thành công.

### 10.7. Archive và exported IPA có thể khác

Export có thể chọn signing/provisioning phù hợp phương thức phân phối, nên entitlements/certificate metadata của archive và export phải được xét theo stage. Cần inspect artifact thực định upload/phân phối sau export, không chỉ archive trước đó.

Lập ledger:

| Stage | Artifact reference | Claims evidence | Authorization evidence | Trạng thái |
| --- | --- | --- | --- | --- |
| Archive | Archive ID/hash convention | Host + extension extraction | Build signing records | NOT_RUN |
| Export | IPA hash + export log ID | Exported host + extension | Distribution profile/workflow | NOT_RUN |
| Store processing | Provider build ID | Evidence có thể quan sát theo kênh | Store acceptance/state | NOT_RUN |
| Tester install | Device/build/channel | Runtime access and diagnostics | Intended distribution route | NOT_RUN |

Không bắt các tệp ở các stages có cùng hash. Thay vào đó giữ provenance liên kết chính xác và chỉ so những fields cần bất biến theo policy.

### 10.8. Không coi Simulator là bằng chứng phân phối

Simulator hữu ích cho UI, parser và một số logic, nhưng không đại diện đầy đủ signing/provisioning, thiết bị thật, push, Keychain conditions hay quyền phần cứng. Nếu một feature chưa thử bằng distribution-like build trên thiết bị phù hợp, ghi rõ phần còn thiếu.

Khi bài test chỉ cần kiểm comparator với plist synthetic, simulator còn không cần thiết; unit fixture có thể chứng minh logic parser. Nhưng parser PASS không chứng minh signed IPA thực có cùng claims.

### 10.9. Readback bằng artifact độc lập với project settings

Một quy trình kiểm đáng tin:

~~~text
Approved capability contract
  -> inspect exact exported artifact
  -> parse each executable's actual entitlements/plist
  -> compare to contract and authorization evidence
  -> record mismatches and unsupported checks
  -> run device feature states on the linked candidate
~~~

Project settings dùng để sửa nguyên nhân, không dùng để ghi đè observed values. Nếu source nói App Group production còn export claim staging, giữ finding actual staging để truy bước resolve/sign/export.

## 11. iOS: purpose strings, background modes và privacy declarations

### 11.1. Purpose string giải thích mục đích truy cập

`NSCameraUsageDescription` và các usage descriptions liên quan là cấu hình Info.plist cho tài nguyên được bảo vệ, không phải entitlement được profile cấp. Bản build phải chứa nội dung đúng tính năng, đúng target và localization thích hợp; không kiểm chỉ key có tồn tại.

Ví dụ cho SurveyPad:

~~~xml
<key>NSCameraUsageDescription</key>
<string>Chụp ảnh hiện trường để đính kèm vào phiếu bạn đang tạo.</string>
<key>NSLocationWhenInUseUsageDescription</key>
<string>Thêm vị trí hiện tại vào phiếu khi bạn chọn Gắn vị trí.</string>
~~~

Đây là wording minh họa, cần product/legal/localization review theo sản phẩm. Nó không nói app theo dõi nền vì fixture không có nhu cầu đó. Không dùng câu chung “để cải thiện trải nghiệm” nếu không giải thích truy cập nào và lợi ích tại thời điểm hỏi.

### 11.2. Kiểm Info.plist sau build và localization thực

Xcode có thể sinh/merge Info.plist từ build settings; file nguồn không luôn tồn tại như một plist cố định trong project. Phải đọc plist được đóng gói và kiểm localization ở artifact. [Managing your app’s information property list values](https://developer.apple.com/documentation/bundleresources/managing-your-app-s-information-property-list)

Checklist purpose strings:

1. Key cần cho API thực có trong target sẽ gọi API.
2. Giá trị là string đúng kiểu, không rỗng/placeholder.
3. Nội dung mô tả use case được duyệt, không mâu thuẫn hành vi.
4. Ngôn ngữ hỗ trợ có bản dịch phù hợp và fallback đã kiểm.
5. Không còn key/wording của feature bị bỏ như microphone capture.
6. API được gọi sau hành động rõ ràng, không chỉ vì app khởi động.
7. Denied/restricted state không bị diễn giải sai thành lỗi mạng.

Nếu không thể kích hoạt prompt vì thiết bị đã cấp quyền từ trước, đó là setup thiếu cho test wording; tạo trạng thái test phù hợp thay vì đánh PASS từ ảnh onboarding.

### 11.3. Purpose key thiếu và quyền bị từ chối là lỗi khác

Thiếu cấu hình cần cho truy cập tài nguyên có thể dẫn đến lỗi nghiêm trọng lúc gọi API theo nền tảng. User từ chối sau prompt là một state bình thường. Hai trường hợp cần evidence và remediation khác:

~~~text
Missing configuration:
  fix packaged Info.plist / build setting / target;
  rebuild and recheck API path.
Denied by user:
  keep declaration truthful;
  show supported fallback;
  recheck state when relevant without coercion.
~~~

Không chữa missing usage description bằng cách thêm entitlement ngẫu nhiên. Không chữa deny bằng cách đổi purpose string để hứa một mục đích khác với việc app làm.

### 11.4. Background Modes là cấu hình, không phải vé chạy vô hạn

Với chức năng cần Background Modes, kiểm đúng `UIBackgroundModes` và các cấu hình API liên quan. OS vẫn điều phối thời gian/tài nguyên; bật nhiều modes không tạo bảo đảm task sẽ chạy ngay hoặc luôn sống sau mọi cách đóng app. [Configuring background execution modes](https://developer.apple.com/documentation/xcode/configuring-background-execution-modes)

Đối với F-SYNC, capability review cần hỏi công việc thực là gì: background transfer, opportunistic processing hay một luồng người dùng đang chờ. Không bật `audio`, `location` hoặc `voip` để giữ app sống cho upload phiếu nếu không có feature tương ứng.

### 11.5. Kiểm BGTask configuration theo API được dùng

Nếu dự án thực dùng BGTaskScheduler, lập mapping task identifier, registration/submission và cấu hình plist theo loại task. Không đánh dấu required identifiers chỉ vì code có một lớp tên `SyncWorker`; cần biết API iOS native mà nó gọi.

~~~yaml
backgroundWorkRecord:
  feature: F-SYNC
  implementation: "BGTaskScheduler only if actually used"
  permittedIdentifiers: "approved identifiers observed in final plist"
  backgroundModes: "only required modes for chosen API"
  durableQueue: "application-owned persistent outbox"
  noExecutionGuarantee: true
  completionAndExpirationHandling: NOT_RUN
  restartRecovery: NOT_RUN
~~~

Record này không khẳng định SurveyPad đã chọn BGTaskScheduler. Nếu app chỉ dùng background URLSession, review theo đường đó và không thêm BGTask keys để checklist “đủ”.

### 11.6. Privacy manifest không cấp quyền truy cập

Privacy manifest mô tả dữ liệu/API reasons theo yêu cầu Apple cho app và SDK. Nó là bề mặt review khác với signed entitlements và runtime permission. Một file khai báo đúng không cấp camera, không thay usage description và không chứng minh backend chỉ thu đúng dữ liệu đã nói. [Bundle Resources](https://developer.apple.com/documentation/bundleresources)

Khi nâng SDK:

1. Xác định SDK có privacy manifest/config liên quan được đóng gói không.
2. Đối chiếu declared data/reasons với hành vi và tài liệu SDK đang dùng.
3. Kiểm yêu cầu hiện hành của Apple cho API/SDK/category ấy.
4. Xem feature flag có thay dữ liệu thu thập ở runtime không.
5. Ghi finding tách biệt: privacy declaration, capability claim hoặc runtime access.

Không sao chép reason codes từ ứng dụng khác vì cùng SDK mà không kiểm use case.

### 11.7. Store disclosures không thay binary audit

Khai báo App Privacy/Data safety và các forms liên quan ở cửa hàng phải phản ánh thực tế app cùng SDK. Binary permission list giúp tìm câu hỏi cần điều tra nhưng không tự sinh được mọi câu trả lời về collection, sharing, retention hoặc processing phía server.

Nếu app không xin Contacts nhưng SDK gửi device identifiers, một permission-only audit vẫn có thể bỏ dòng dữ liệu ấy. Nếu app xin camera để chụp rồi chỉ giữ offline, permission có mặt không tự chứng minh ảnh được upload; cần theo luồng dữ liệu thật.

### 11.8. Bảng nối cấu hình với hành vi

| Feature | Static evidence | Runtime evidence | Disclosure review |
| --- | --- | --- | --- |
| Camera capture | Purpose key, API path, required config | Grant/deny, actual capture, save/cancel | Ảnh có gửi đi đâu, theo thao tác nào |
| Foreground location | Purpose keys/API path phù hợp | Denied/precision/device state | Location được lưu/chia sẻ thế nào |
| Push | Entitlement/workflow/provider setup | Authorization state và route test | Token/notification data handling |
| Shared inbox | App Group claims/authorization | Host/extension read/write scope | Retention và account ownership |
| Background sync | API-specific plist/config | Interruption/retry/expiration handling | Transfer/cellular/user controls |

Mỗi cột có owner chuyên môn phù hợp. Không bắt một reviewer đọc entitlements phải tự suy chính sách lưu trữ server khi thông tin chưa có; ghi gap và owner chịu trách nhiệm.

## 12. iOS: kiểm capability theo tính năng và theo target

### 12.1. App Groups: cùng nhóm, đúng mục đích, đúng dữ liệu

Trong fixture, host và share extension dùng một App Group production được duyệt để trao item `SHARE-009`. Kiểm tĩnh cần xác nhận hai target claim đúng group và được authorize; kiểm động cần xác nhận truy cập container thật qua API được hỗ trợ.

Một positive test:

~~~text
1. Start authorized share flow with a synthetic item.
2. Extension stages a complete item with durable metadata.
3. Extension completes or is terminated after safe staging point.
4. Host opens and discovers the staged item exactly once.
5. Host imports into the correct signed-in account after validation.
6. Shared staging is removed only after durable successful import.
~~~

Không dùng group shared container làm nơi bỏ mọi token hoặc dữ liệu nhiều tenant không có ownership. Capability chỉ cho phép mở container; ứng dụng vẫn phải quản dữ liệu bên trong đúng account.

### 12.2. Negative test cho shared container

Các ca độc lập:

| Ca | Setup | Expected |
| --- | --- | --- |
| SG-A | Host production, extension thiếu claim group cần | Không coi feature PASS; lỗi được phát hiện trước ship |
| SG-B | Host claim prod group, extension claim stage group | Static mismatch hoặc import không hoạt động; NO-GO cho feature |
| SG-C | Extension nhận item khi chưa có account xác định | Staging không tự gán cho account đoán; host xác nhận ownership |
| SG-D | A import rồi logout; B mở app | B không thấy item/dữ liệu riêng của A |
| SG-E | Extension bị dừng giữa copy | Host không nhập tệp dở như item hoàn chỉnh |
| SG-F | User hủy share | Không tạo phiếu trùng hoặc xóa bản gốc ngoài scope |

Test `SG-D` không chứng minh extension không có quyền OS đọc group; nó chứng minh lớp dữ liệu ứng dụng không lộ account. Cần ghi chính xác ý nghĩa của oracle.

### 12.3. Keychain access groups: kiểm continuity và isolation

Nếu một feature/auth SDK dùng Keychain groups, review values trong từng executable và dữ liệu đã tạo bởi bản cũ. Cùng Bundle ID không tự chứng minh access-group values vẫn như trước, nhất là sau thay đổi team/provisioning hoặc cấu hình SDK.

Cần kiểm:

1. Fresh install tạo/đọc credential synthetic đúng group.
2. Update từ bản cũ mở lại được credential theo đặc tả, hoặc reauth có chủ đích.
3. Extension chỉ truy cập credential nếu thiết kế cho phép.
4. Logout/account switch không làm B dùng credential A.
5. Thiết bị locked/unlocked và điều kiện bảo vệ dữ liệu được test khi feature phụ thuộc.
6. Lỗi đọc credential không bị chữa bằng cách sao chép plaintext sang shared preferences/file.

Khả năng đọc Keychain không thay xác thực server hoặc phân quyền resource. Nếu credential cũ bị revoke, app phải xử lý đúng protocol thay vì coi đó là capability signing mismatch.

### 12.4. Push cần tách consent, entitlement và delivery

Với iOS, ba phép kiểm cần records riêng:

~~~text
Authorization UI state:
  user allows/denies/provisional or other supported state.
Signed/distribution configuration:
  push-related entitlement and intended environment/workflow.
Provider/device integration:
  token routing, topic, provider authentication and observed delivery.
~~~

Một token được tạo không tự chứng minh banner sẽ hiển thị; một banner hiển thị không chứng minh quyền đọc phiếu khi user mở deep link. Kiểm route đến đúng synthetic account và backend vẫn kiểm authorization.

Không copy APNs private key vào IPA để “kiểm push cùng binary”. Đó là server credential, không phải entitlement của app.

### 12.5. Associated Domains: claim đúng chưa đủ

Bản ký có thể claim domain đúng nhưng association server sai, cache chưa cập nhật hoặc URL route không thuộc path được phép. Capability audit ghi claim; integration test xác nhận OS association và xử lý URL trên thiết bị.

Trong phạm vi bài, không triển khai lại quy trình đăng ký identifiers/domains. Điểm cần nhớ là entitlement chứa domain không tự tạo quyền đọc record đằng sau URL. Khi B mở link `SUR-118` của A, backend phải từ chối dù OS đã mở đúng app.

### 12.6. Camera và photo import không nên kéo microphone theo quán tính

Một camera flow quay video có âm thanh sẽ có hợp đồng khác với chụp ảnh tĩnh. SurveyPad chỉ chụp ảnh nên microphone là forbidden trong fixture, trừ khi sản phẩm chính thức thêm feature và thay policy được review.

Đối với chọn ảnh/tài liệu, xác định API picker và phạm vi URL/item access, vòng đời quyền truy cập và copy vào storage bền vững trước khi giữ reference để xử lý sau. Không suy mọi import đều cần quyền đọc toàn bộ thư viện.

### 12.7. Tác vụ nền phải giữ dữ liệu khi không được chạy

Một capability hợp lệ không bảo đảm F-SYNC chạy trước khi user mất mạng. Dữ liệu phải được lưu bền vững trước khi schedule. Khi OS hết thời gian hoặc hủy task, app không được báo server ACK giả, xóa originals hoặc cấp quyền rộng hơn để “cố chạy”.

Kịch bản cơ bản:

~~~text
Persist report + image references + operation ID
  -> request background opportunity under chosen API
  -> may run now, later, or not in the observation window
  -> if interrupted, leave recoverable durable state
  -> foreground resume can reconcile and continue safely
~~~

Report test cần phân biệt `scheduled` với `executed` và `executed` với `server accepted`. Nếu chưa có execution trong thời gian quan sát, không tự gọi capability thiếu; kiểm registration/config và dùng test hooks được nền tảng hỗ trợ trong môi trường phù hợp.

### 12.8. Device restrictions không phải lúc nào là lỗi signing

Thiết bị doanh nghiệp, parental controls, phần cứng hỏng hoặc chính sách hệ thống có thể hạn chế tài nguyên. Test cần ghi managed/unmanaged context nếu ảnh hưởng. Không cố vượt restriction để làm test xanh.

Khi camera unavailable, app nên báo trạng thái có thể hành động theo UX và vẫn giữ phiếu. Root cause chỉ được gán entitlement/profile khi có evidence tương ứng; không dùng mọi `not authorized` string như một kết luận signing bị sai.

## 13. Quy trình review một candidate trước phân phối

### 13.1. Bắt đầu bằng một snapshot có thể tái kiểm

Trước khi inspect, khóa phạm vi đọc:

~~~yaml
reviewId: CAP-REVIEW-042
candidate: surveypad-4.3.0-rc1
sourceReference: "approved protected commit reference"
policyReference: surveypad-prod-capabilities-v3
platforms: [android, ios]
channels: [google-play-test-track, testflight]
androidArtifact: "exact AAB reference and measured hash"
iosArtifact: "exact exported IPA reference and measured hash"
expectedTargets: "approved target/module inventory"
requestedDecision: "capability readiness for the stated test channels"
reviewState: NOT_RUN
~~~

Snapshot không cần chứa private signing material. Nó phải đủ để người khác lấy đúng artifact, đúng policy và hiểu kết luận áp dụng cho kênh nào. Nếu một artifact được build lại giữa review, cấp record mới hoặc cập nhật rõ revision cùng evidence bị vô hiệu.

### 13.2. Quy trình chín bước

1. **Xác nhận intent:** tính năng bật, môi trường, channel, supported OS và policy revision.
2. **Xác nhận provenance:** artifact đúng nguồn/build job và có hash đo từ tệp đang đọc.
3. **Inventory:** Android modules/components; iOS executable targets và bundle configuration.
4. **Trích actual:** manifest, entitlements, plist, profile evidence theo đúng stage.
5. **So policy:** thiếu/thừa/sai giá trị/sai target/sai kiểu dữ liệu.
6. **So authorization:** signer role, profile/resource/channel requirements liên quan.
7. **Kiểm động:** grant/deny/revoke/limited/interruption theo rủi ro và feature.
8. **Kiểm update/data:** candidate nâng từ bản cũ và giữ dữ liệu đang chờ.
9. **Quyết định:** findings, owner, mandatory gates, limitations và kế hoạch xử lý.

Đây là workflow review, không tự tạo quyền publish. Nếu nhiệm vụ chỉ kiểm nội bộ, output là dossier và decision đề xuất; người có thẩm quyền của quy trình phát hành thực hiện bước phân phối đã được tổ chức cho phép.

### 13.3. Khi nào dừng sớm?

Dừng upload/đưa vào phân phối dự kiến khi đã có bằng chứng rõ về:

- Capability claim không được authorize ở kênh mục tiêu.
- Development/debug access còn trong binary distribution trái policy.
- Capability thừa rủi ro cao chưa có mục đích và chưa xử lý.
- Host/extension dùng sai shared resource làm lộ hoặc trộn dữ liệu.
- Quyền bị từ chối khiến mất nháp/originals hoặc gửi operation dưới account sai.
- Artifact đang kiểm không phải artifact được đề nghị upload.

Vẫn có thể tiếp tục kiểm độc lập trên artifact bị chặn trong môi trường test để thu đầy đủ findings, nếu không tạo thêm tác động và quy trình cho phép. “Dừng phát hành” không bắt buộc xóa mọi evidence hoặc ngừng điều tra nguyên nhân.

### 13.4. Không để warning tự biến thành ngoại lệ

Một warning của công cụ có thể là informational, deprecated metadata hoặc dấu hiệu lỗi thật. Reviewer phân loại theo hậu quả và policy. Chữ `warning` không tự cho phép bỏ qua một entitlement thừa; chữ `error` của một diagnostic không tự chứng minh user data đã bị lộ.

Mẫu phân tích:

~~~text
Observed diagnostic:
  exact sanitized message and tool version
Affected boundary:
  parsing / signature / authorization / runtime / disclosure
Evidence:
  artifact hash and relevant field or behavior
Consequence:
  install blocked / feature failed / excess access / data loss / unknown
Disposition:
  fix before distribution / approved non-gating warning / more evidence needed
~~~

Một exemption phải có scope, owner, lý do và hạn xem lại theo policy. Không dùng exemption để gọi một kiểm chưa chạy là PASS.

### 13.5. Điều tra finding đúng lớp

| Finding | Nơi sửa thường cần xem | Điều không nên làm |
| --- | --- | --- |
| Android quyền mới từ SDK | SDK config/module/version, merge rules | Xóa ngẫu nhiên mọi declaration của SDK |
| Android service type sai | Công việc thực, manifest, runtime start path | Thêm tất cả FGS types cho đủ |
| iOS entitlement source đúng, export sai | Configuration, sign/export inputs | Sửa file plist trong IPA đã ký |
| App Group thiếu ở extension | Extension target và authorization | Copy toàn bộ host entitlements |
| Purpose string chưa localize | Build/plist/localization pipeline | Thêm prompt text ở UI app rồi bỏ system key |
| Deny làm app crash | Native access guard, lifecycle, fallback | Ép user cấp mọi quyền ở onboarding |
| Background task chưa chạy | Config, schedule evidence, OS conditions | Bật modes không liên quan để giữ app sống |
| Store declaration không khớp SDK | SDK data flow và disclosures | Suy collection chỉ từ permission count |

Remediation cần tạo candidate mới khi nội dung đóng gói/ký đổi. Những test bị ảnh hưởng phải chạy trên candidate mới; các checks không bị ảnh hưởng có thể được liên kết có lý do theo chính sách tổ chức.

### 13.6. Kiểm quyền không chỉ làm ở ngày phát hành

Các trigger nên tạo capability diff:

~~~text
new SDK/plugin or version upgrade
new native module or extension
build flavor/configuration change
target SDK / SDK toolchain change
profile or capability-resource change
feature flag changing sensitive behavior
new background work implementation
change to shared storage or IPC surface
re-sign/export route change
~~~

Trigger sớm giúp phát hiện sai lệch trước lúc cần submit gấp. Nhưng gate cuối vẫn đọc artifact actual: review ở PR không thay kiểm sau build khi dependency resolution hoặc CI overrides có thể thay kết quả.

### 13.7. Quyết định theo phạm vi

Nếu Android static PASS nhưng iOS share extension BLOCKED, không ghi “mobile capabilities PASS”. Có thể kết luận rõ từng nền tảng/kênh và đề xuất phát riêng khi quy trình sản phẩm cho phép. Không tự mở rộng quyết định Android sang iOS vì hai nền tảng dùng cùng feature list.

Nếu một feature bị tắt hoàn toàn ở release bằng cơ chế đáng tin và artifact không claim quyền tương ứng, có thể đánh N/A cho test feature đó sau review scope. Feature flag remote có thể bật lại thì cần xem cả quyền đã đóng gói và guard cho cấu hình tương lai được phép; “đang tắt hôm nay” không tự miễn review binary.

## 14. Xây validator có kiểu dữ liệu và trạng thái không biết

### 14.1. Tách extraction khỏi policy decision

Một thiết kế dễ kiểm:

~~~mermaid
flowchart LR
  ART["Exact signed artifact"] --> EX["Platform extractor"]
  EX --> MODEL["Typed observed model + extraction status"]
  POL["Approved versioned policy"] --> CMP["Comparator by field semantics"]
  AUTH["Authorization records"] --> CMP
  MODEL --> CMP
  CMP --> FIND["Findings and evidence references"]
  FIND --> GATE["Mandatory gate decision"]
~~~

Extractor không tự xóa values không hiểu. Comparator không tự chạy lệnh ký hoặc sửa artifact. Decision layer không coi mọi warning/finding có cùng độ nặng.

### 14.2. Observed model tối thiểu

~~~typescript
// Teaching schema, not an extractor implementation.
type ReadState = "OK" | "MISSING" | "ERROR" | "UNSUPPORTED";
type CheckState = "PASS" | "FAIL" | "BLOCKED" | "NOT_RUN" | "N/A";

type EvidenceRef = {
  artifactSha256: string;
  artifactStage: string;
  targetPath: string;
  toolVersion: string;
  capturedAtUtc: string;
  outputReference: string;
};

type ObservedField = {
  readState: ReadState;
  dataType?: "boolean" | "string" | "array" | "dictionary";
  value?: unknown;
  evidence: EvidenceRef;
  errorCategory?: string;
};

type Finding = {
  ruleId: string;
  target: string;
  state: CheckState;
  expected: string;
  observed: string;
  evidenceReferences: string[];
  owner: string;
};
~~~

`readState=MISSING` nghĩa là extractor đọc thành công phần chứa field nhưng không có key. `ERROR` nghĩa là chưa đọc được đáng tin; không thể dùng cùng một `undefined` để đại diện cả hai rồi kết luận quyền vắng.

### 14.3. So boolean theo policy cụ thể

~~~typescript
// Pure illustrative comparison for one Boolean-only rule.
function compareBoolean(
  field: ObservedField,
  expected: boolean,
  absenceAllowed: boolean
): "PASS" | "FAIL" | "BLOCKED" {
  if (field.readState === "ERROR" || field.readState === "UNSUPPORTED") {
    return "BLOCKED";
  }
  if (field.readState === "MISSING") {
    return absenceAllowed ? "PASS" : "FAIL";
  }
  if (field.dataType !== "boolean" || typeof field.value !== "boolean") {
    return "FAIL";
  }
  return field.value === expected ? "PASS" : "FAIL";
}
~~~

Hàm không tự quyết `absenceAllowed` cho mọi entitlement. Rule đã review phải truyền đúng giá trị. Trong implementation thật, result nên chứa lý do và reference; snippet chỉ làm rõ việc không ép string thành boolean.

### 14.4. Bộ tự đối chiếu cho comparator

| Input đọc được | Expected | Cho phép vắng? | Kết quả logic |
| --- | --- | --- | --- |
| Boolean false | false | Không | PASS |
| Boolean true | false | Không | FAIL |
| String `"false"` | false | Không | FAIL vì sai kiểu |
| MISSING | false | Có | PASS cho đúng rule này |
| MISSING | false | Không | FAIL |
| ERROR | false | Có | BLOCKED |
| UNSUPPORTED | true | Có | BLOCKED |
| Boolean false | true | Có | FAIL |

Đây là expected output của logic ví dụ, không phải kết quả kiểm artifact. Test parser/comparator với fixtures giúp bắt lỗi logic, nhưng cần kiểm integration extraction riêng với tool output thật.

### 14.5. So tập hợp có required và forbidden

Với một trường đã được xác định dùng semantics tập hợp, tách các kết quả:

~~~text
missingRequired = required - actual
unexpected = actual - allowed
presentForbidden = actual intersect forbidden

PASS only when:
  extraction is reliable
  AND missingRequired is empty
  AND unexpected is empty under the selected rule
  AND presentForbidden is empty
~~~

Không dùng chỉ `required ⊆ actual`: một app có đủ camera/network cùng thêm microphone/all-files access vẫn sẽ PASS sai theo rule ấy. `allowed` cần mô tả optional values được duyệt, không tự lấy mọi thứ từ profile làm allowed của sản phẩm.

### 14.6. Giữ condition thay vì làm phẳng dữ liệu

Observed Android permission nên có cấu trúc như:

~~~yaml
name: android.permission.EXAMPLE_PERMISSION
sourceElement: uses-permission
maxSdkVersion: "observed integer or ABSENT"
otherApplicableAttributes: "typed observed values"
module: base
packagedArtifactReference: "exact artifact evidence"
mergeOriginReference: "when available"
~~~

Tên permission là placeholder minh họa schema, không phải quyền Android thật. Mô hình cần đủ để comparator biết phạm vi API. Lấy mỗi `name` thành set rồi bỏ attributes có thể báo sai cả thiếu lẫn thừa.

Observed iOS claim cũng cần target và stage; cùng key/value ở share extension development và host App Store export không là cùng record.

### 14.7. Không parse XML/plist bằng regex đơn giản

Regex dễ bỏ namespace, whitespace, duplicate-like structures, escaped content và kiểu dữ liệu. Dùng parser phù hợp định dạng, validate thành công và trả lỗi khi dữ liệu không hợp lệ. Đối với manifest binary/protobuf, dùng công cụ hỗ trợ artifact format trước khi parse output đã xác định.

Cũng cần kiểm file output có thuộc invocation hiện tại không. Một extractor failure để lại file cũ là lỗi CI phổ biến: parser đọc file cũ thành công và báo PASS cho artifact mới chưa được inspect.

### 14.8. Unknown entitlement phải có đường xử lý

~~~text
Known field with supported comparator:
  evaluate intent + authorization + stage rule.
Known field, unsupported platform version:
  BLOCKED, request version-specific review.
Unknown field:
  preserve key and typed value in restricted evidence;
  classify sensitive metadata;
  request capability owner review;
  do not auto-allow based on prefix alone.
~~~

Một prefix `com.apple.developer` cho biết namespace, không cho biết mọi value dưới nó hợp lệ cho sản phẩm. Không dùng rule “tất cả key Apple đều được phép” hoặc “mọi key không biết đều xóa” để tránh công việc review.

### 14.9. Policy là dữ liệu được review

Policy có revision, owner, change reason và mapping feature. Người sửa app không nên tự chỉnh expected trong cùng job không được review để hợp thức quyền thừa. Có thể dùng review code/policy chung khi quy trình cho phép, miễn bằng chứng intent và reviewer độc lập vẫn thấy rõ.

Một diff policy tốt nói: thêm capability nào, feature nào cần, tài nguyên được cấp ở đâu, target/kênh nào dùng, test mới nào bảo vệ và có dữ liệu cũ nào chịu ảnh hưởng. Một dòng “update snapshot” không đủ khi snapshot thay quyền nhạy cảm.

## 15. CI/CD: đặt gate quanh bản đã ký và bản được phân phối

### 15.1. Trình tự pipeline có thể kiểm chứng

~~~text
Reviewed source and dependency resolution
  -> build selected variant/scheme
  -> sign/export through authorized workflow
  -> record exact artifact hashes and target inventory
  -> extract manifest / plist / entitlements / profile evidence
  -> compare to independently approved capability policy
  -> upload only the approved inspected artifact
  -> link store processing/build identifier
  -> install through intended test distribution channel
  -> run feature-state and update/data tests
  -> authorized release decision under organizational workflow
~~~

Build/sign/upload có thể nằm trong cùng hệ thống, nhưng evidence boundaries phải giữ. Việc đặt gate sau ký giúp thấy claims cuối, còn kiểm sớm ở PR giúp giảm vòng lặp khi quyền thừa được SDK đưa vào.

### 15.2. Gate trước upload và gate sau processing

| Giai đoạn | Có thể xác minh | Chưa đủ để tuyên bố |
| --- | --- | --- |
| Pre-build | Intent, selected configuration, policy revision | Artifact actual đúng |
| Post-sign/export | Static claims, metadata, signature/integrity scope | Store sẽ chấp nhận và device feature chạy |
| Store processing | Provider acceptance/state theo kênh | Mọi tester đã cài và cấp quyền |
| Test-channel device | Actual grant paths, feature/runtime behavior | Mọi OS/cohort chưa thử đều đạt |
| Production observation | Hành vi trong scope telemetry cho phép | Không có lỗi ở mọi thiết bị |

Một gate sau processing không thay gate trước upload: store có thể chấp nhận entitlement không cần cho sản phẩm. Một static gate không thay device test: profile hợp lệ vẫn có thể gặp denied hoặc restrictions.

### 15.3. Bảo vệ artifact khỏi bị thay giữa kiểm và upload

Dùng tham chiếu immutable khi hệ thống hỗ trợ và kiểm hash tại bước upload. Không dựa vào tên `app-release.aab` trong thư mục có nhiều jobs ghi đồng thời. Nếu upload job build lại từ source, đó là artifact khác cần evidence phù hợp, dù commit giống.

~~~text
inspectedArtifactHash == selectedUploadArtifactHash
policyRevisionUsed == approvedPolicyRevisionForCandidate
signedArtifactReference == QAArtifactReferenceByProvenance
~~~

Đối với store-delivered build, không đòi hash của bản cài bằng hash của AAB/IPA upload. Cần liên kết provider build ID và test route, vì processing có thể tạo artifact khác theo cơ chế nền tảng.

### 15.4. Quyền inspect nhỏ hơn quyền ký

Job trích permissions/entitlements của artifact không cần download toàn bộ vault signing secrets. Nếu phải query developer resource, ưu tiên quyền chỉ đọc phù hợp. Tách credential dùng kiểm state với credential có quyền sửa capabilities hoặc publish theo khả năng hệ thống.

Không chạy untrusted pull-request scripts trong môi trường có production signing keys chỉ vì chúng cần inspect APK. Có thể build test artifacts không có secrets và chạy static policy logic; production artifact inspection nằm trong workflow được bảo vệ.

### 15.5. Log đủ chứng minh, ít dữ liệu thừa

Nên lưu:

- Artifact hash, type, stage và provider build reference.
- Tên target/module và trường cần so.
- Rule ID, expected/observed đã lọc, tool version, status.
- Public signer/team/resource references khi policy cho phép.
- Test setup, OS/device class, timestamp và evidence link.

Không lưu private key, signing password, bearer token, raw device token hoặc file người dùng. Full profile có thể chứa device identifiers; output ấy cần quyền và retention riêng thay vì được đính mặc định vào report công khai.

### 15.6. Cách CI xử lý lỗi extractor

Kịch bản:

~~~text
Job has artifact A.
Command intended to extract host entitlements exits nonzero.
Old host-entitlements.plist remains from artifact B.
Parser reads old file and returns valid structure.
~~~

Biện pháp: workspace riêng từng job, output filename chứa target/stage hoặc ID, xóa/khởi tạo output theo cơ chế an toàn của job, kiểm command status và gắn output với artifact hash trong cùng record. Không có liên kết ấy thì parser thành công vẫn không chứng minh artifact A đã được đọc.

### 15.7. Các test validator có ý nghĩa

Với implementation validator thật, nên có fixtures cho:

1. Permission required bị thiếu nhưng extraction OK.
2. Forbidden permission có mặt cùng toàn bộ required permissions.
3. Entitlement boolean sai kiểu.
4. Profile allowance rộng hơn concrete claim hợp lệ.
5. Claim ngoài product policy dù profile cho phép.
6. Extractor lỗi và không có actual đáng tin.
7. Host PASS, extension FAIL.
8. Policy channel mismatch và artifact hash mismatch.

Các fixtures này kiểm logic quyết định. Chúng không chứng minh SDK/toolchain thực trích đúng mọi format; cần integration samples nhỏ có expected values đã xác minh và công cụ pin rõ khi triển khai validator.

### 15.8. Không dùng điểm tổng vượt mandatory gate

Nếu 19/20 rule PASS nhưng rule thứ 20 là App Group sai scope, tỷ lệ 95% không cho phép bỏ lỗi. Decision engine nên kiểm bắt buộc:

~~~text
if any mandatory FAIL:
  NO_GO
else if any mandatory BLOCKED or NOT_RUN:
  BLOCKED
else:
  evaluate residual non-mandatory issues under release policy
~~~

`N/A` cần lý do kiến trúc/phạm vi, không là nút chuyển màu xanh. Một extension thực có trong IPA không được đánh N/A chỉ vì QA chưa có người kiểm.

## 16. Native và đa nền tảng: plugin không xóa ranh giới quyền

### 16.1. API chung không có nghĩa capability giống nhau

Một abstraction `capturePhoto()` có thể gọi Android camera API, Android intent hoặc iOS camera framework. Mỗi đường có yêu cầu và lifecycle khác. Một thư viện đa nền tảng trả `permissionDenied` không cho biết bản iOS có thiếu usage description hay Android có dùng declaration sai.

Reviewer cần map:

~~~text
Shared feature API
  -> plugin/native adapter version
  -> Android implementation and manifest contributions
  -> iOS implementation, plist and entitlement contributions
  -> exported target/module inventory
  -> runtime state translation to shared domain model
~~~

Giữ mapping này khi đánh giá chọn đa nền tảng: nó giảm code UI dùng chung nhưng vẫn cần người chịu trách nhiệm native release surface.

### 16.2. Plugin có thể thay native project khi generate

Một config plugin hoặc template có thể thêm permission, plist key, URL scheme, service hoặc entitlement. Sau khi regenerate native project, một chỉnh tay từng làm trước đó có thể mất hoặc bị thêm lại. Kiểm artifact sau build và quản lý cấu hình từ nguồn tạo ra nó.

Ví dụ lỗi giả định:

~~~text
Shared config disables voice notes.
Plugin template still adds microphone usage description.
Android library manifest still requests RECORD_AUDIO.
UI hides voice-note button, but native surface remains broader.
~~~

Fix không chỉ là ẩn nút. Cần kiểm config plugin, native dependency/module và regenerated outputs; sau đó rebuild và inspect đúng candidate.

### 16.3. Native permission state không nên bị làm phẳng quá mức

Một shared enum chỉ có `allowed/denied` có thể làm mất limited/restricted/notDetermined hoặc precision information theo platform. Sản phẩm cần biểu diễn đủ để chọn fallback đúng mà không tạo false assurance.

~~~typescript
// Domain-level example, not a universal OS permission API.
type AccessAssessment = {
  feature: "capture" | "location" | "import" | "notifications";
  state: "available" | "needsUserChoice" | "limited" |
         "denied" | "restricted" | "unavailable" | "unknown";
  canContinueWithoutAccess: boolean;
  precisionOrScope?: string;
  nativeReasonCategory?: string;
};
~~~

Không lưu raw platform error có thông tin nhạy cảm vào analytics tự do. Native adapter dịch reason đủ dùng cho support/debug trong môi trường có kiểm soát.

### 16.4. Permission callback và account epoch

Trong app dùng shared state, callback có thể đến sau khi màn hình hoặc account đã đổi. Ví dụ A mở picker, sau đó logout; B đăng nhập trước khi picker callback hoàn tất. Kết quả ảnh không được tự gắn vào phiếu của B hoặc đưa ảnh A vào cache đang hiển thị cho B.

Có thể gắn request context:

~~~text
requestId
featureId
originating account/tenant reference
session generation or cancellation token
intended draft identifier
lifecycle owner
~~~

Khi callback về, xác minh request vẫn hợp lệ trước khi mutate state. Cách triển khai token/epoch cụ thể tùy kiến trúc; capability grant chỉ cho truy cập tài nguyên, không cấp quyền gắn dữ liệu vào mọi session.

### 16.5. Tác vụ nền qua plugin cần kiểm native scheduler

Một API shared `scheduleSync()` có thể dùng WorkManager ở Android và một giải pháp khác ở iOS. Nếu adapter iOS chỉ ghi queue và chờ foreground, không được quảng bá là tác vụ sẽ chạy như Android trong mọi trạng thái.

Review hỏi:

1. Native API nào thực sự dùng trên từng platform?
2. Manifest/plist/capabilities cần những gì?
3. OS version và distribution restrictions nào áp dụng?
4. App bị dừng giữa task thì state durable ở đâu?
5. User từ chối quyền liên quan thì công việc nào vẫn làm được?
6. Callback có thể chạy khi account đổi không?
7. Test hooks/dev mode có tạo hành vi khác bản phân phối không?

Những câu trả lời giúp chọn native hay đa nền tảng dựa trên mức kiểm soát cần thiết, thay vì dựa vào số dòng code share.

### 16.6. Nâng plugin là thay đổi capability surface

Changelog “bug fixes” không đảm bảo native metadata không đổi. So lockfiles/dependency versions và artifact diff. Nếu plugin mang thêm một SDK quảng cáo, camera/video module hoặc background service, review quyền và privacy data flow mới trước release.

Nếu plugin không cho cấu hình giảm quyền phù hợp, lựa chọn có thể là module hẹp hơn, version khác được hỗ trợ, native adapter tự quản hoặc đổi cách triển khai tính năng. Không bắt người dùng cấp quyền không liên quan chỉ vì thư viện khó cấu hình.

### 16.7. WebView/JavaScript bridge thêm một lớp caller

Ứng dụng hybrid có thể expose camera/location qua bridge. OS permission granted cho app không đồng nghĩa mọi web content được quyền gọi bridge. Kiểm origin/navigation policy, message validation và feature-specific authorization theo kiến trúc thực.

Một page không tin cậy không được dùng bridge để chụp/lấy vị trí chỉ vì host đã cấp quyền trước đó. Đây là kiểm caller boundary bổ sung; signed entitlements và manifest chỉ là một lớp nền tảng.

### 16.8. Bộ hồ sơ cần giao giữa shared và native owners

~~~text
shared feature contract and fallback behavior
plugin/native adapter versions and generated-config inputs
Android packaged permission/component diff
iOS per-target entitlement/plist/profile summary
runtime state mapping and unsupported states
background scheduling guarantees actually offered
account/lifecycle callback cancellation rules
device/channel evidence and open findings
~~~

Nếu không có native owner cho một nền tảng, đó là rủi ro tổ chức cần giải quyết, không là lý do bỏ capability audit ở nền tảng ấy.

## 17. Ma trận 64 ca kiểm quyền và capability

### 17.1. Cách dùng ma trận

`CAP-01` đến `CAP-64` là **kế hoạch thử nghiệm**, không phải 64 kết quả đã thực hiện. Mỗi ca cần platform/target/stage/channel, exact candidate reference, expected, observed và evidence. Chọn những ca áp dụng theo kiến trúc; N/A cần lý do, ca thiếu điều kiện phải giữ BLOCKED hoặc NOT_RUN.

Không tạo tất cả tổ hợp quyền × thiết bị × trạng thái bằng phép nhân cơ học. Ưu tiên đường dữ liệu nhạy cảm, thay đổi SDK/target, embedded targets, update từ bản cũ và các trạng thái từ chối/gián đoạn có thể làm mất dữ liệu.

### 17.2. CAP-01–CAP-08: intent và chất lượng evidence

| ID | Setup/thao tác | Oracle cần đối chiếu |
| --- | --- | --- |
| CAP-01 | Không có approved feature-to-permission policy | BLOCKED; không tạo expected từ artifact |
| CAP-02 | Artifact có hash khác bản QA đề nghị kiểm | Dừng liên kết QA sai; xác định candidate đúng |
| CAP-03 | Extractor lỗi, output file cũ còn lại | ERROR/BLOCKED; không parse output cũ thành PASS |
| CAP-04 | Parser đọc được field vắng | MISSING khác ERROR; so rule cho absence |
| CAP-05 | Boolean entitlement là string `"false"` | Type mismatch được phát hiện |
| CAP-06 | Field mới chưa có comparator | UNKNOWN/BLOCKED và owner review |
| CAP-07 | Cùng policy dùng nhầm channel development/distribution | Không áp rule sai stage; sửa context trước kết luận |
| CAP-08 | Required checks đủ nhưng có forbidden claim | FAIL dù required set đầy đủ |

Các ca này kiểm tính đáng tin của quy trình. Nếu extractor không đáng tin, device smoke test có thể vẫn chạy nhưng không thể thay phần evidence tĩnh bị thiếu.

### 17.3. CAP-09–CAP-16: Android manifest và SDK

| ID | Setup/thao tác | Oracle cần đối chiếu |
| --- | --- | --- |
| CAP-09 | Direct camera feature, final package thiếu declaration cần | Static FAIL; sửa build/config theo implementation |
| CAP-10 | SDK thêm `RECORD_AUDIO` ngoài policy SurveyPad | Finding quyền thừa, truy nguồn merger |
| CAP-11 | Removal rule loại microphone nhưng SDK vẫn gọi audio | Runtime/config FAIL; không coi removal đủ |
| CAP-12 | Permission cũ có `maxSdkVersion` đúng scope | Parser giữ condition; comparator không làm phẳng |
| CAP-13 | Camera feature vô ý `required=true` | Review distribution/device support diff |
| CAP-14 | SDK thêm exported receiver không có caller control dự kiến | Bề mặt component FAIL/requires review |
| CAP-15 | Provider URI grant phạm vi hẹp cho tệp được chọn | Caller được phép chỉ mở scope đã cấp |
| CAP-16 | Caller không được cấp cố đọc/ghi provider | Từ chối; không dùng quyền app làm confused deputy |

Negative caller tests cần ứng dụng thử và dữ liệu synthetic trong môi trường được phép. Không dùng app người khác để tìm cách đọc dữ liệu ngoài scope.

### 17.4. CAP-17–CAP-24: Android installed runtime

| ID | Setup/thao tác | Oracle cần đối chiếu |
| --- | --- | --- |
| CAP-17 | Fresh install, user deny camera | Phiếu chữ vẫn lưu, không crash/lặp ép prompt |
| CAP-18 | Grant camera rồi revoke khi app background | Recheck khi trở lại; draft và originals còn |
| CAP-19 | Location chỉ approximate theo OS hỗ trợ | UI/data không gọi là precise; fallback đúng |
| CAP-20 | Device location service tắt nhưng permission có | Phân biệt unavailable với permission denied |
| CAP-21 | Notification denied ở OS/target áp dụng | In-app status đúng, không xóa outbox vì thiếu banner |
| CAP-22 | Special permission không được cấp | Dùng API kiểm riêng/fallback; không generic runtime request |
| CAP-23 | FGS thiếu type/permission/prerequisite theo API áp dụng | Gate hoặc runtime test phát hiện, không auto-add mọi type |
| CAP-24 | App debug hoạt động, signed release-like build chưa thử | Runtime release scope NOT_RUN, không mượn debug PASS |

Thiết bị có sẵn grants từ nhiều lần thử trước cần được nhận diện; nếu test mục tiêu là prompt/deny fresh state, pre-granted setup không đáp ứng điều kiện.

### 17.5. CAP-25–CAP-32: AAB, module và đường phân phối

| ID | Setup/thao tác | Oracle cần đối chiếu |
| --- | --- | --- |
| CAP-25 | Base manifest PASS, feature module chưa inspect | Inventory incomplete; module scope BLOCKED |
| CAP-26 | Dynamic feature chưa được delivery trên device | Feature runtime NOT_RUN |
| CAP-27 | Local APK set ký debug, Play build ký app signer | Ghi role riêng; không claim local test đại diện signer Play |
| CAP-28 | Upload AAB accepted nhưng chưa tester install | Store acceptance khác runtime permission evidence |
| CAP-29 | APK manifest đúng nhưng verify signature fail | Integrity gate FAIL riêng với capability contents |
| CAP-30 | Artifact bị sửa sau inspection | Hash/provenance mismatch; candidate cần kiểm lại |
| CAP-31 | Update bỏ permission cũ, chưa thử installed grant state | Update state unverified, không suy từ fresh install |
| CAP-32 | Direct APK test PASS, Play-delivered path chưa thử | Report giới hạn channel, không mở rộng scope |

Một kết quả static trên AAB có thể có giá trị cho declarations trong bundle, nhưng không đủ để nói feature module đã cài hoặc grant state trên thiết bị đã đúng.

### 17.6. CAP-33–CAP-40: iOS claims và authorization

| ID | Setup/thao tác | Oracle cần đối chiếu |
| --- | --- | --- |
| CAP-33 | Signed host thiếu App Group bắt buộc | Product capability FAIL |
| CAP-34 | Profile allows wildcard, binary claim concrete đúng rule | Không false-fail vì XML khác nguyên văn |
| CAP-35 | Profile cho phép nhiều groups, binary claim group ngoài product policy | Product policy FAIL dù platform authorization có thể hợp lệ |
| CAP-36 | Claim entitlement chưa được resource/profile authorize | Authorization FAIL/BLOCKED theo evidence |
| CAP-37 | `get-task-allow` không phù hợp distribution policy | Debug access gate FAIL; truy signing/export inputs |
| CAP-38 | Host PASS nhưng extension thiếu required claim | Per-target FAIL, toàn feature không PASS |
| CAP-39 | Extension copy toàn host claims thừa | Excess capability finding theo target |
| CAP-40 | Stage không bắt buộc embedded profile, có alternate evidence hợp lệ | Không false-fail chỉ vì thiếu file; review evidence scope |

Không tự viết “mọi claims phải bằng profile” trong oracle. Authorization comparison cần đúng key/platform và không vượt phần toolchain hỗ trợ.

### 17.7. CAP-41–CAP-48: iOS plist, export và thiết bị

| ID | Setup/thao tác | Oracle cần đối chiếu |
| --- | --- | --- |
| CAP-41 | Camera path thiếu purpose key cần | Configuration FAIL trước ship |
| CAP-42 | Purpose key có placeholder hoặc ngôn ngữ sai | Content/localization FAIL theo supported locale |
| CAP-43 | Bật background audio chỉ để giữ upload | Purpose/config FAIL; chọn API phù hợp |
| CAP-44 | BGTask keys có nhưng registration/handling chưa kiểm | Không claim background feature PASS |
| CAP-45 | Archive claims đúng, export claims khác ngoài policy | Export-stage FAIL; artifact upload cần sửa |
| CAP-46 | Simulator smoke PASS, device capability chưa thử | Device scope NOT_RUN |
| CAP-47 | Camera denied/restricted | UI fallback đúng; draft không mất |
| CAP-48 | Permission thay đổi trong Settings, app cold-start | Trạng thái được đọc lại và data retained |

Wording purpose strings cần người đọc ngôn ngữ đó hoặc quy trình localization kiểm; một assertion `string.length > 0` chỉ chứng minh không rỗng, không chứng minh nội dung đúng.

### 17.8. CAP-49–CAP-56: chia sẻ dữ liệu và gián đoạn

| ID | Setup/thao tác | Oracle cần đối chiếu |
| --- | --- | --- |
| CAP-49 | Share extension stages item rồi bị dừng | Host chỉ nhập item hoàn chỉnh; dữ liệu có thể phục hồi |
| CAP-50 | Host và extension dùng khác App Group | Static/runtime mismatch bị chặn trước ship |
| CAP-51 | Update giữ credential theo access-group design | Đọc lại hoặc reauth đúng đặc tả, không plaintext workaround |
| CAP-52 | A mở picker, logout/B login trước callback | Callback không gán tài sản A sang B |
| CAP-53 | URI/URL access hết hiệu lực trước upload | Lỗi phục hồi hoặc copy/persist hợp lệ; không mất original đã nhận trách nhiệm |
| CAP-54 | Background task hết thời gian giữa transfer | Outbox/originals giữ; retry không tạo operation mới trái protocol |
| CAP-55 | B mở link được OS route tới app cho record A | Backend deny; capability link không cấp quyền resource |
| CAP-56 | Shared container có item account A khi B mở app | B không thấy/import trái owner; state isolation đúng |

Ca CAP-53 cần đặc tả rõ mốc ứng dụng đã nhận trách nhiệm lưu dữ liệu. Không thể cam kết giữ một file mà app chưa từng copy/được quyền giữ; UX phải phân biệt import hoàn tất với mới chọn reference.

### 17.9. CAP-57–CAP-64: plugin, disclosure và release gate

| ID | Setup/thao tác | Oracle cần đối chiếu |
| --- | --- | --- |
| CAP-57 | Plugin update thêm native permission/plist key | Capability diff được review theo feature |
| CAP-58 | Shared enum làm mất limited/restricted state | Adapter/domain handling FAIL nếu UX sai |
| CAP-59 | Privacy manifest hiện diện nhưng runtime quyền thiếu | Không coi disclosure là grant; kiểm lớp tương ứng |
| CAP-60 | Store form nói khác dữ liệu SDK thực thu | Disclosure/data-flow finding có owner |
| CAP-61 | CI lấy expected từ actual artifact | Test design FAIL, expected phải độc lập |
| CAP-62 | Mandatory check BLOCKED, mọi check còn lại PASS | Decision BLOCKED, không tính điểm để GO |
| CAP-63 | 28 reports/6 originals trước update, sau còn 28/5 | Data integrity FAIL dù static claims PASS |
| CAP-64 | Static, authorization, runtime/update evidence đủ theo scope | Có cơ sở decision trong scope, vẫn cần approval workflow |

Không có ca nào ở đây được đánh PASS tự động. Mẫu report phải có observed thực, ngày/giờ và người chịu trách nhiệm khi triển khai.

### 17.10. Mẫu record một ca runtime

~~~yaml
caseId: CAP-18
candidate: surveypad-4.3.0-rc2
platform: android
target: "installed package under review"
artifactReference: "provider build ID + artifact provenance"
channel: "authorized test track"
osAndDevice: "measured test setup"
initialPermissionState: "camera granted"
action: "revoke in Settings while app is backgrounded; return and capture"
expected:
  - "recheck access and handle unavailable/denied state"
  - "retain SUR-118 revision 4"
  - "retain six pending originals before ACK"
observed: "NOT_RUN"
status: NOT_RUN
evidence: []
owner: "mobile QA role"
~~~

Giá trị `observed=NOT_RUN` trong mẫu cố ý ngăn nhầm kế hoạch với kết quả. Khi dùng thật, điền quan sát cụ thể thay vì chỉ đổi status sang PASS.

## 18. Tình huống xuyên suốt: SurveyPad RC1 cần chặn trước phân phối

### 18.1. Các phát hiện giả lập ở RC1

Giả sử review thu được bốn quan sát synthetic:

| Finding | Quan sát RC1 | Policy được duyệt | Tác động cần điều tra |
| --- | --- | --- | --- |
| SP-C1 | Android có `RECORD_AUDIO` từ SDK annotation | Không có voice feature | Quyền thừa và code path SDK |
| SP-C2 | iOS host App Group prod, share extension group stage | Cùng shared inbox prod được authorize | Share import sai/không hoạt động |
| SP-C3 | Export iOS có debug access ngoài policy distribution | Distribution không cho access ấy | Chọn profile/export workflow sai |
| SP-C4 | Android deny camera làm màn hình reset draft | Phiếu chữ phải lưu được khi deny | Mất dữ liệu/lifecycle state |

Bốn findings là dữ kiện bài tập, không phải scan trên repository/project thật. RC1 có thể đã build và ký thành công; điều đó không làm những khác biệt này thành chấp nhận được.

### 18.2. Phân loại findings trước khi sửa

`SP-C1` là excess declaration có nguồn dependency; cần biết SDK có gọi audio hay chỉ khai báo. `SP-C2` là per-target value mismatch cùng authorization/runtime sharing. `SP-C3` là distribution signing/export configuration. `SP-C4` là runtime fallback/data state.

Không sửa cả bốn bằng một “clean build”. Clean build có thể loại stale outputs nhưng không thay intent, SDK template, target entitlements hay logic reset draft. Cần chỉ ra nguyên nhân và candidate mới chứa thay đổi gì.

### 18.3. Quyết định RC1

**NO-GO cho kênh phân phối dự kiến trong tình huống này.** SP-C2/SP-C3 chưa phù hợp capability contract, SP-C4 vi phạm dữ liệu bắt buộc; SP-C1 chưa có nhu cầu được duyệt. Giữ hashes và report RC1, không sửa report cũ thành PASS sau khi code thay.

Có thể tiếp tục các checks an toàn trong môi trường test để xem còn finding khác, nhưng không dùng tester thật có dữ liệu công việc chưa đồng bộ. Tạo fixtures synthetic có khả năng phục hồi và giới hạn quyền tài khoản test.

### 18.4. Kế hoạch sửa SP-C1

1. Dùng merger evidence xác nhận dependency/version tạo microphone declaration.
2. Xác định cấu hình/module SDK hỗ trợ annotation text/photo mà không voice.
3. Review thay đổi dependency lock/config và các generated native settings.
4. Nếu dùng manifest removal rule, chứng minh không còn code path cần microphone.
5. Build candidate mới, inspect AAB/APK và kiểm annotation/camera/deny.
6. Kiểm không phát sinh component/service mới ngoài policy sau đổi SDK.
7. Ghi capability diff và owner review nâng SDK lần tới.

Không thêm microphone purpose string iOS chỉ để hai nền tảng “đối xứng”. Mỗi platform cần surface đúng implementation của nó.

### 18.5. Kế hoạch sửa SP-C2

Xem configuration của share extension, entitlement source được chọn, resource authorization và export result. Sửa **đúng group đã được duyệt** cho extension; không tạo group mới đoán tên hoặc copy mọi claims của host.

Retest tối thiểu:

~~~text
host and extension actual claims match the approved shared inbox scope
profile/resource evidence authorizes each target as required
extension stages SHARE-009 atomically enough for recovery contract
host imports exactly once after successful staging
A/B account isolation and cancellation behavior remain correct
~~~

Nếu item staging chưa có owner xác định, host phải có bước gán theo phiên hợp lệ và UX được thiết kế. Entitlement không quyết định item thuộc tenant nào.

### 18.6. Kế hoạch sửa SP-C3

Truy selected signing configuration, profile/channel, export options và managed signing records. Tạo exported candidate bằng workflow distribution phù hợp, rồi inspect lại actual debug-related claim theo rule stage/channel.

Không sửa trực tiếp `get-task-allow` trong IPA đã ký. Không coi một `codesign --verify` thành công sau thao tác ký lại thủ công là bằng chứng store sẽ chấp nhận bản được xử lý sai nguồn. Quy trình sửa phải giữ provenance từ source/build đến export được duyệt.

### 18.7. Kế hoạch sửa SP-C4

Reproduce với draft `SUR-118`, revision 4, trước thao tác camera. Xem quyền được kiểm ở đâu, request callback gắn lifecycle nào và vì sao denied làm state reset. Lưu state cần bền vững trước khi rời màn hình/đưa quyền cho UI hệ thống; request callback chỉ cập nhật trạng thái truy cập, không tạo lại draft trống.

Retest không chỉ deny một lần:

- Deny rồi tiếp tục nhập chữ và lưu.
- Grant rồi revoke trong Settings; trở lại/cold-start.
- Mở prompt rồi app bị recreation theo điều kiện test.
- A mở camera/picker rồi account đổi trước callback.
- Cancel camera không tạo ảnh trống và không xóa ảnh đã staged.

Sửa logic permission cần hiểu state ownership; việc bọc mọi lỗi bằng `try/catch` mà vẫn reset draft chỉ làm lỗi ít lộ hơn.

### 18.8. RC2 là candidate mới

Sau sửa, gán release candidate `4.3.0-rc2`, đo hashes mới và giữ liên kết findings RC1 → remediation → evidence RC2. Build number/version reservation theo workflow thực của tổ chức/cửa hàng; không tự khẳng định phải tăng trong mọi build chưa upload.

Một dossier RC2 cần tách:

~~~text
Fixed in source/config:
  code review / dependency change / target config / export plan
Observed in actual artifact:
  permissions, entitlements, plist, signature evidence
Observed on intended test channel/device:
  grant, deny, sharing, update and data behaviors
Still unknown:
  any unsupported OS/device/target or missing authorization evidence
~~~

“Đã sửa” không tự bằng “đã retest”. Có thể cùng ticket có trạng thái code fixed nhưng validation pending.

### 18.9. Kiểm update có dữ liệu cũ

Cài bản trước qua đường phù hợp và chuẩn bị 28 reports cùng 6 pending originals. Trước ACK, update tới RC2 rồi so:

| Bất biến | Expected sau update |
| --- | --- |
| Số phiếu synthetic | 28, không tự tăng/giảm do permission flow |
| Original images đang chờ | 6, có reference hợp lệ để đọc |
| `SUR-118` | Revision 4 và owner A/NORTH còn |
| `OP-SUR-118-1` | Cùng ID và owner, vẫn PENDING nếu chưa ACK |
| Grant state | Đo thực tế, không giả theo source config |
| Share staging | Không nhập trùng `SHARE-009` sau restart |

Sau đó thử denied/revoked states mà không gỡ app. Gỡ/cài mới có thể làm mất chính dữ liệu cần chứng minh giữ được; fresh install là ca khác.

### 18.10. Quyết định RC2 có điều kiện bằng chứng

Nếu mọi mandatory gate có evidence đạt, không còn excess claim chưa giải thích, authorization đúng và update/deny data invariants PASS, release owner có cơ sở tiếp tục workflow phân phối được phép. Nếu một mandatory case chưa chạy, ghi BLOCKED/NOT_RUN đúng nghĩa.

Trong tài liệu này RC2 vẫn là giả lập; không có approval hoặc publish thật. Điều kiện “nếu đạt” dùng để học decision logic, không tạo ra kết quả PASS cho binary chưa có.

## 19. Bài tập độc lập và đầu ra cần nộp

### 19.1. Quy tắc bài tập

Các phần A–J dưới đây **độc lập**, trừ các mốc thời gian trong cùng phần. Dùng dữ liệu synthetic và không cộng các số phiếu/ảnh giữa hai phần. Người học giải trước, sau đó đọc phần tự đối chiếu. Các fingerprints, profile references và hashes mô tả bằng nhãn, không phải giá trị mật mã hợp lệ để deploy.

Mục tiêu là viết ra kết luận có scope và evidence còn thiếu, không đoán “GO” từ số kiểm xanh.

### 19.2. Phần A — thiếu, thừa và grant

Đề:

~~~text
Approved Android features:
  direct photo capture, text reports, network sync.
Required declarations for the given implementation:
  INTERNET, CAMERA.
Forbidden for this product:
  RECORD_AUDIO, READ_CONTACTS.
Actual APK extraction succeeds:
  INTERNET, CAMERA, RECORD_AUDIO.
Device runtime:
  CAMERA denied by user.
~~~

Nộp: phân loại mỗi quan sát; static policy PASS/FAIL; deny có phải thêm một signing failure không; app cần làm gì để vẫn đáp ứng phiếu chữ. Không dùng việc camera denied để bỏ finding microphone thừa.

### 19.3. Phần B — profile allowance và product policy

Đề iOS giả định:

~~~text
Profile authorization for a particular supported comparison:
  keychain access groups allow PREFIX.*
Approved product claims:
  PREFIX.com.example.surveypad
Actual signed claim:
  PREFIX.com.example.surveypad
  PREFIX.com.example.otherproduct
Both are concrete strings under that prefix.
~~~

Nộp hai kết luận riêng: authorization theo dữ kiện cho có đủ không; product policy có đạt không. Vì sao không copy mọi giá trị profile cho phép vào binary? Không khái quát wildcard rule này sang các entitlement khác.

### 19.4. Phần C — host và extension

Đề:

~~~text
Approved shared inbox App Group label: GROUP-PROD.
Host exported claim: GROUP-PROD.
Share extension exported claim: GROUP-STAGE.
Host signature verification: successful in the stated tool context.
Extension signature verification: successful in the stated tool context.
No device share import has been run.
~~~

Nộp: kết luận static theo target, giá trị của hai signature checks, trạng thái runtime, nơi cần sửa và bộ retest tối thiểu. Đừng đổi expected thành GROUP-STAGE chỉ để matching.

### 19.5. Phần D — số phút của trạng thái quyền

Timeline độc lập dùng UTC:

~~~text
09:00: A opens SUR-118 and persists revision 4.
09:04: camera permission request launched.
09:05: A denies camera.
09:06: A adds text and saves locally.
09:10: A backgrounds app.
09:18: user changes camera setting to granted.
09:21: user returns and selects Capture.
09:23: one new synthetic image is durably staged.
~~~

Nộp: thời gian từ deny đến lần capture request tiếp theo, thời gian từ setting change đến action, và vì sao app không nên giữ boolean denied từ 09:05 để quyết định mãi. Các mốc không yêu cầu app tự chụp ngay lúc 09:18.

### 19.6. Phần E — import và quyền truy cập tạm

Đề:

~~~text
User selects an external image at 10:00.
App saves only its URI/URL reference, not a durable owned copy.
At 10:03 app reports "import complete" and queues background upload.
At 10:20 process/device state changes; external access is no longer usable.
At 11:00 upload cannot open the source.
The app has no original bytes under its controlled durable storage.
~~~

Nộp: tìm mốc UX cam kết quá sớm; nêu hai chiến lược hợp lệ có điều kiện (durable copy hoặc quyền access persist được API cho phép); những kiểm nào cần có trước khi báo import hoàn tất; cách xử lý khi nguồn không còn mà không xin quyền đọc toàn bộ storage theo quán tính.

### 19.7. Phần F — engine comparator và parser lỗi

Cho bốn records độc lập:

| Record | readState | dataType/value | Rule |
| --- | --- | --- | --- |
| F1 | OK | Boolean false | Expected false, absence allowed |
| F2 | OK | String `"false"` | Expected false, absence allowed |
| F3 | ERROR | Không có value đáng tin | Expected false, absence allowed |
| F4 | MISSING | Không có key | Expected false, absence forbidden |

Nộp PASS/FAIL/BLOCKED theo comparator minh họa và lý do. Record nào được phép coi là giá trị false? Record nào cần sửa extractor thay vì sửa capability source?

### 19.8. Phần G — denominator không thay mandatory gate

Đề:

~~~text
40 planned checks for a candidate.
34 PASS with evidence.
2 N/A with approved architectural reasons.
2 NOT_RUN.
1 BLOCKED because profile/resource evidence unavailable.
1 FAIL because extension claims wrong App Group.
Wrong App Group is a mandatory gate.
~~~

Nộp: số ca đã có kết quả thực PASS/FAIL, số ca chưa có bằng chứng đủ; nếu báo tỷ lệ PASS thì denominator nào cần nói rõ; quyết định có được GO không. Không gộp N/A vào PASS để tăng tỷ lệ.

### 19.9. Phần H — background capability và outbox

Đề:

~~~text
Candidate has required API-specific background configuration verified.
28 reports and 6 pending originals are durable at T0.
OP-SUR-118-1 is PENDING, owner A/NORTH.
OS gives one background opportunity.
Network transfer starts, then task expires before server ACK.
App restarts later in foreground.
~~~

Nộp: state nào phải giữ, khi nào được xóa originals/mark complete theo protocol, tại sao capability verified không bảo đảm task hoàn tất, test nào kiểm retry/idempotency/account ownership. Không yêu cầu OS chạy lại đúng một số phút cố định chưa có bảo đảm nền tảng.

### 19.10. Phần I — plugin update

Đề:

~~~text
Shared feature list did not change.
Plugin version update regenerates native projects.
Android final manifest adds RECORD_AUDIO.
iOS final Info.plist adds microphone usage description.
Voice-note UI is disabled by remote feature flag.
No code-path or data-flow review has been done.
~~~

Nộp: có được N/A vì UI ẩn không; cần đọc/kiểm những lớp nào trong dự án thật; sửa ở generated output hay cấu hình nguồn; cách chứng minh candidate mới không còn surface thừa. Nếu sản phẩm muốn bật voice feature, những thay đổi contract nào cần được duyệt trước?

### 19.11. Phần J — bảo toàn dữ liệu và phép tính

Đề độc lập:

~~~text
Before update: 28 reports, 6 pending original images.
After update, before any server ACK: 28 reports, 5 pending originals.
One reference still exists in the database but bytes are unreadable.
All static permission and entitlement checks PASS.
~~~

Nộp: tỷ lệ originals còn đọc được, số originals mất khả năng dùng, kết luận gate dữ liệu và vì sao DB reference không thay bytes. Không làm tròn 5/6 thành mức bảo toàn chấp nhận được.

### 19.12. Đầu ra dossier cuối bài

Người học nộp một hồ sơ gồm:

1. Feature-to-capability contract theo platform/target/channel.
2. Bảng source of truth cho expected và evidence của actual.
3. Android manifest/component diff và nguồn dependency.
4. iOS per-target claims/profile/plist comparisons đúng semantics.
5. Kế hoạch device states: grant/deny/revoke/limited/restart.
6. Update/data invariants và kịch bản callback/account change.
7. Kết quả A–J, phép tính và các giả định đã dùng.
8. Mandatory gates cùng quyết định có scope, owner và phần còn BLOCKED.

Dossier có thể chưa phải production-ready vì thiếu môi trường thực; điều quan trọng là nó nói rõ thiếu gì và không giả evidence.

## 20. Tự đối chiếu bài tập A–J

### 20.1. Đáp án A — thừa permission và deny là hai trục

Static policy **FAIL** vì `RECORD_AUDIO` có mặt nhưng forbidden theo dữ kiện. `INTERNET` và `CAMERA` đáp ứng required declarations của implementation đã cho; không thể bỏ finding microphone vì required set đã đủ.

Camera bị user từ chối là runtime state cần hỗ trợ, không tự là signing failure. App phải cho tiếp tục phiếu chữ, lưu/reopen được draft và chỉ request lại hoặc dẫn Settings theo trạng thái/UX phù hợp khi user quay lại tính năng. Cần kiểm actual denied handling, không sửa grant bằng công cụ rồi mượn kết quả happy path.

### 20.2. Đáp án B — authorized chưa bằng cần thiết

Theo đúng giả định riêng của bài, hai concrete groups đều nằm dưới allowance `PREFIX.*`, nên **authorization comparison đã mô tả không phát hiện ngoài prefix**. Nhưng product policy chỉ cho `PREFIX.com.example.surveypad`; claim `PREFIX.com.example.otherproduct` là **excess capability FAIL**.

Không copy mọi allowance vào claims vì profile có thể cho phạm vi lớn hơn nhu cầu của app. Kết luận này chỉ áp dụng comparator/key đã cho; với entitlement khác phải dùng semantics riêng, không coi mọi dấu `*` là generic glob.

### 20.3. Đáp án C — ký hợp lệ cho cấu hình sai

Host claim `GROUP-PROD` phù hợp phần policy của nó; extension claim `GROUP-STAGE` **FAIL** so với expected. Hai signature checks chỉ nói phần verify đã chạy thành công trong ngữ cảnh công cụ, không chứng minh shared inbox đúng scope hay device import đã chạy.

Runtime vẫn **NOT_RUN**. Sửa extension target/configuration và authorization inputs theo group được duyệt, rearchive/export rồi inspect cả hai. Retest share item hoàn chỉnh, cancel/termination recovery, import đúng một lần và A/B isolation. Không sửa trực tiếp IPA hoặc đổi expected để nhận staging group ngoài intent.

### 20.4. Đáp án D — thời gian và recheck

Từ deny 09:05 đến Capture action 09:21 là **16 phút**. Từ setting change 09:18 đến action 09:21 là **3 phút**. App cần đọc lại authorization ở thời điểm hợp lý/lần dùng; boolean denied cache từ 09:05 không còn mô tả state hiện tại.

Người dùng chỉ yêu cầu Capture lúc 09:21, nên grant lúc 09:18 không cho app tự bắt đầu chụp. Ảnh chỉ được báo staged khi bước lưu bền vững thực hiện lúc 09:23 theo fixture; draft revision 4 đã lưu từ 09:00 phải còn trong toàn timeline.

### 20.5. Đáp án E — reference không phải quyền sở hữu bytes

Mốc “import complete” 10:03 quá sớm nếu hợp đồng hứa ảnh sẵn sàng để upload nhưng app chỉ giữ reference chưa có quyền đọc bền vững. Cần một trong các chiến lược phù hợp API: copy hợp lệ vào storage app quản trước khi hoàn tất import, hoặc persist access khi provider/API cho phép rồi kiểm truy cập/recovery và giới hạn của cơ chế đó.

Trước khi báo xong cần xác nhận dữ liệu đọc được, metadata/reference được commit an toàn, quota/error/cancel được xử lý và có đường restart. Khi nguồn mất, báo item cần chọn lại hoặc phục hồi theo UX; không xin all-files access chỉ để che việc lưu reference sai vòng đời.

Android photo picker hỗ trợ truy cập những item được chọn, thay vì toàn bộ thư viện; trường hợp làm việc dài cần xem cơ chế giữ access phù hợp API. Đây là lý do phải kiểm vòng đời grant bên cạnh permission list. [Android Photo picker](https://developer.android.com/training/data-storage/shared/photo-picker)

### 20.6. Đáp án F — giữ lỗi đọc khác false

| Record | Kết luận | Lý do |
| --- | --- | --- |
| F1 | PASS | Đọc thành công đúng Boolean false |
| F2 | FAIL | String không phải Boolean theo rule |
| F3 | BLOCKED | Không có observed value đáng tin |
| F4 | FAIL | Rule không cho phép key vắng |

Chỉ F1 là false thật. F3 cần điều tra extraction/tool/format/output linkage trước khi sửa capability source. F2 có thể là dữ liệu source sai hoặc parser chuyển kiểu sai; phải xác định lớp tạo observed type thay vì mặc định sửa entitlement trên giấy.

### 20.7. Đáp án G — phép đếm có giới hạn

Có **35 ca đã có kết quả PASS/FAIL**: 34 PASS và 1 FAIL. Có **3 ca chưa có bằng chứng đủ để kết luận**: 2 NOT_RUN và 1 BLOCKED. Hai N/A là loại khỏi phạm vi có lý do, không được tính PASS.

Nếu báo `34/35≈97,14%` thì phải nói đó là tỷ lệ trong các ca đã thực hiện có kết quả PASS/FAIL, không phải tỷ lệ readiness. `34/40=85%` dùng tổng kế hoạch, còn `34/38≈89,47%` dùng số ca áp dụng sau loại hai N/A; mỗi denominator trả lời câu hỏi khác. Mandatory App Group **FAIL khiến NO-GO**, bất kể tỷ lệ nào.

### 20.8. Đáp án H — capability không là ACK

Giữ 28 reports, 6 originals cùng reference hợp lệ, operation ID và owner A/NORTH. Nếu chưa có server ACK hợp lệ theo protocol, không đánh complete hoặc xóa originals chỉ vì network transfer đã bắt đầu. Khi foreground trở lại, reconcile state và retry theo protocol idempotency, không đổi operation ID tùy tiện.

Cần test task expiration, process restart, partial transfer, response đến muộn và account switch. Capability/config verified chỉ xác nhận đầu vào nền tảng, không dành sẵn thời gian/mạng để hoàn tất. Nếu server đã nhận nhưng client chưa biết, reconciliation/idempotency giải quyết sự không chắc chắn; permission escalation không giải quyết nó.

### 20.9. Đáp án I — feature flag không xóa native surface

Không được N/A chỉ vì nút voice-note ẩn. Actual native outputs đã thêm microphone surface và chưa có code/data-flow review. Cần đọc cấu hình plugin nguồn, generated project, native dependencies, manifest/plist cuối, code path khởi tạo và feature flag behavior.

Sửa nơi tạo cấu hình để regeneration không đưa quyền trở lại; kiểm candidate mới sau rebuild. Nếu muốn bật voice feature, thay contract mục đích microphone, permission/usage descriptions, disclosure/data-flow review, target/channel requirements và grant/deny/revoke/lifecycle tests. Remote toggle không tự tạo user consent hay authorization còn thiếu.

### 20.10. Đáp án J — mất một original vẫn là lỗi

Tỷ lệ originals đọc được là `5/6≈83,33%`; có **1 original không còn dùng được**. Một DB reference còn tồn tại không thay bytes. Gate dữ liệu **FAIL/NO-GO** trong fixture vì trước ACK app có trách nhiệm giữ đủ originals đang chờ.

Static permission/entitlement PASS không chữa lỗi storage/lifecycle. Cần điều tra khi nào bytes mất quyền truy cập hoặc bị cleanup, bảo toàn evidence, sửa ownership/durability và retest update/deny/restart. Không yêu cầu user uninstall để “thử lại” khi dữ liệu chưa phục hồi.

## 21. Runbook chẩn đoán và sửa đúng lớp

### 21.1. Runbook chung bảy bước

1. Ghi **giai đoạn lỗi**: extraction, build/sign/export, store processing, install, first use hay restart.
2. Khóa candidate reference, hash/provenance, target, stage, channel và OS/device setup.
3. Ghi expected từ policy/authorization độc lập và actual từ evidence đáng tin.
4. Phân loại missing/excess/unauthorized/wrong value/wrong target/runtime state/data loss.
5. Điều tra nguồn tạo giá trị hoặc logic xử lý, không sửa artifact đã ký tại chỗ.
6. Tạo candidate/evidence mới khi cần, chạy checks chịu ảnh hưởng và giữ lịch sử failure.
7. Kết luận theo mandatory gates, owner và phần còn chưa xác minh.

Nếu có lộ dữ liệu hoặc mất dữ liệu người dùng thật, đi theo quy trình incident của tổ chức song song. Một finding không nên bị đóng thành “cấu hình build” nếu hậu quả đã vượt ra client.

### 21.2. Android quyền thừa sau nâng dependency

**Triệu chứng:** final manifest có permission mới ngoài policy. Kiểm đúng artifact và condition của declaration, tìm merge origin/dependency version, xác định feature/code path, rồi chọn cấu hình/module/version hoặc removal rule có test phù hợp.

**Điều kiện đóng:** candidate mới không còn declaration ngoài ý định; code không cố dùng API bị loại; feature hiện hữu hoạt động; component/service diff được giải thích. Không đóng chỉ vì permission prompt chưa xuất hiện trên một máy đã cấp/từ chối từ trước.

### 21.3. iOS “entitlement not allowed” hoặc capability không hoạt động

**Triệu chứng:** build/export/install báo entitlement hoặc runtime resource access fail. Kiểm per-target signed claim, profile/resource allowance và stage/channel; đối chiếu đúng typed values và rule của key. Xem target configuration, managed signing resource và export inputs.

**Điều kiện đóng:** product claims đúng, authorization có evidence, artifact distribution mới được kiểm và device feature đạt trong scope. Không thêm wildcard/claims rộng để bỏ lỗi; không dùng profile development khác kênh làm bằng chứng distribution.

### 21.4. iOS purpose key thiếu hoặc sai nội dung

**Triệu chứng:** truy cập protected resource lỗi hoặc prompt hiển thị nội dung sai. Đọc Info.plist đóng gói của target gọi API và localization thực; truy generated build settings/source file tương ứng. Sửa mục đích đúng feature, rebuild rồi thử trạng thái chưa hỏi ở locale mục tiêu.

**Điều kiện đóng:** key đúng kiểu, wording được review, prompt đúng tình huống và denied flow vẫn dùng được. Một string không rỗng chưa đủ để đóng content/localization finding.

### 21.5. Permission denied rồi mất draft

**Triệu chứng:** chọn từ chối/hủy làm màn hình hoặc dữ liệu reset. Tạo fixture synthetic, ghi state trước request, trace lifecycle/callback và durable storage boundary. Kiểm request owner có còn cùng draft/account không.

**Điều kiện đóng:** deny, revoke, cancellation, recreation và restart giữ draft/originals theo contract; callback cũ không mutate account mới. Không dùng auto-grant để tránh đường lỗi; không chỉ nuốt exception mà giữ state reset.

### 21.6. Shared container mở được nhưng dữ liệu sai account

**Triệu chứng:** host/extension có entitlement hợp lệ nhưng B thấy item A. Capability authorization có thể đúng; lỗi nằm ở ownership/data isolation của ứng dụng. Ghi item metadata và session transitions bằng dữ liệu synthetic, kiểm staging/import/indexing/cache/late callbacks.

**Điều kiện đóng:** B không truy cập/import dữ liệu A ngoài quyền; orphan/unknown-owner staging có xử lý được thiết kế; logout không xóa dữ liệu pending của A trái policy. Không coi entitlement đúng là lý do bỏ incident account boundary.

### 21.7. Background work không chạy trong cửa sổ quan sát

**Triệu chứng:** configuration đã có nhưng chưa thấy task thực thi. Kiểm API đang dùng, registration/submission, prerequisites, OS/device state và distribution-like behavior; dùng diagnostic/test mechanism chính thức khi phù hợp. Tách “chưa được schedule/run” với “run rồi fail access”.

**Điều kiện đóng:** cấu hình đúng scope, app xử lý thực thi/expiration/restart an toàn và không hứa SLA nền tảng không cung cấp. Nếu còn thiếu actual execution evidence, report phần đó NOT_RUN/BLOCKED; không bật unrelated modes để tạo hoạt động giả.

### 21.8. Release validator báo PASS nhầm

**Triệu chứng:** binary có quyền/claim sai nhưng report xanh. Kiểm expected có lấy từ chính binary không; extractor có đọc output cũ không; required-only check có bỏ forbidden không; array/boolean có bị coercion không; extension có bị bỏ inventory không.

**Điều kiện đóng:** thêm fixture bắt đúng root cause, gắn extraction với artifact hash, phân biệt UNKNOWN và MISSING, chạy lại trên candidate thực. Không chỉ sửa report manual để lần này đúng mà giữ validator sai cho lần sau.

## 22. Release gates, checklist và hồ sơ bằng chứng

### 22.1. Mười sáu gate theo hậu quả

| Gate | Điều kiện bắt buộc khi áp dụng | Evidence tối thiểu |
| --- | --- | --- |
| CG-01 | Intent/policy độc lập, đúng revision | Feature mapping và approved policy reference |
| CG-02 | Candidate/provenance xác định | Exact artifacts, hashes, build/source references |
| CG-03 | Inventory đầy đủ | Modules/executable targets và loại bundle |
| CG-04 | Extraction đáng tin | Tool/version/status/output linkage |
| CG-05 | Android declarations đúng | Required/allowed/forbidden cùng conditions |
| CG-06 | Android component surface đúng | Exported/provider/service/feature review |
| CG-07 | iOS claims đúng per target | Typed entitlement comparison |
| CG-08 | Authorization phù hợp | Profile/resource/channel evidence |
| CG-09 | Distribution debug access đúng policy | Post-export/signed artifact checks |
| CG-10 | Purpose/plist/background configuration đúng | Final plist, locale và API-specific mapping |
| CG-11 | Không claim quyền thừa chưa giải thích | Capability diff và owner disposition |
| CG-12 | Grant/deny/revoke/fallback đúng | Device/channel feature-state tests |
| CG-13 | Sharing/Keychain/account boundary đúng | Positive/negative data isolation tests |
| CG-14 | Update/interruption giữ dữ liệu | Draft/original/outbox/restart evidence |
| CG-15 | Disclosure/SDK data-flow review đủ | Applicable privacy/store review references |
| CG-16 | Decision có scope và owner | Open findings, limits, approval/operation plan |

Không phải app nào cũng có share extension hoặc push. Gate áp dụng được xác định từ kiến trúc đã kiểm, không từ mong muốn giảm số test. `CG-03` giúp tránh bỏ quên một target có thật rồi đánh các gate của nó N/A.

### 22.2. Quy tắc quyết định

- **NO-GO:** Có mandatory FAIL như unauthorized claim, wrong shared resource, unintended debug access hoặc mất pending originals.
- **BLOCKED:** Chưa có evidence bắt buộc, extractor không đọc được đáng tin, profile/resource authorization không xác minh được hoặc runtime target cần thiết chưa thể kiểm.
- **GO trong phạm vi:** Mandatory gates áp dụng có bằng chứng đạt, residual issues được xử lý theo policy và release owner có thẩm quyền chấp thuận.
- **N/A:** Không có bề mặt theo kiến trúc và có lý do rõ; đây là trạng thái kiểm, không phải một decision thay cho GO.

Một quyết định cho test track/TestFlight không tự cho phép production. Những gì đã kiểm ở test channel có thể đóng góp evidence nhưng scope và workflow release vẫn phải xác định riêng.

### 22.3. Checklist tĩnh trước upload

- [ ] Policy đến từ feature intent, không chép danh sách actual làm expected.
- [ ] Artifact hashes/stages và target inventory đã ghi rõ.
- [ ] Tool errors/output cũ không bị diễn giải thành quyền vắng.
- [ ] Android final manifests gồm modules liên quan đã được đọc.
- [ ] Required, optional, forbidden và SDK conditions được giữ đúng.
- [ ] Merge origins của quyền/component mới có owner và lý do.
- [ ] Exported components, provider grants, service types và hardware features được review.
- [ ] iOS host/extensions được inspect riêng, không kế thừa PASS từ host.
- [ ] Signed claims đúng kiểu/value và nằm trong product policy.
- [ ] Authorization comparison dùng semantics của từng key, không raw XML equality chung.
- [ ] Profile/resource evidence đúng channel/stage khi áp dụng.
- [ ] Purpose strings, locales và background configuration khớp API thực.
- [ ] Debug-related access của distribution được kiểm ở artifact sau export.
- [ ] Plugin/generated config không đưa quyền cũ trở lại.
- [ ] Privacy/store declaration findings được giao owner thích hợp.

### 22.4. Checklist động và bảo toàn dữ liệu

- [ ] Test đúng signed/distributed candidate được liên kết bằng provenance.
- [ ] Grant path đạt chức năng chính trên thiết bị phù hợp.
- [ ] Deny/revoke không khóa mọi tính năng không liên quan.
- [ ] Limited/precision/restricted/unavailable states được xử lý khi áp dụng.
- [ ] Process restart và callback đến muộn không làm mất draft.
- [ ] Import hoàn tất chỉ sau mốc dữ liệu/access bền vững đã định nghĩa.
- [ ] Shared inbox/container hoạt động đúng target và ownership.
- [ ] Keychain/access groups còn continuity hoặc reauth đúng đặc tả.
- [ ] Background task interruption không xóa originals trước ACK.
- [ ] A→B account switch không dùng credential/operation ownership của A cho B.
- [ ] Update từ bản cũ giữ count, bytes, revisions, owner và operation IDs theo fixture.
- [ ] Chưa chạy được thì ghi NOT_RUN/BLOCKED, không mượn simulator/debug PASS.

### 22.5. Mẫu capability dossier

~~~yaml
review:
  id: "unique review reference"
  candidate: "exact release candidate"
  purpose: "stated distribution decision"
  policyRevision: "independently approved revision"
artifacts:
  android: "AAB/APK references, measured hashes and roles"
  ios: "archive/export references, measured hashes and stages"
inventory:
  androidModulesAndComponents: "evidence reference"
  iosExecutableTargets: "evidence reference"
staticChecks:
  requiredAndForbidden: "rule results"
  androidMergeDiff: "origin and disposition"
  iosClaimsAndAuthorization: "per-target typed comparisons"
  plistPurposeAndBackground: "configuration and locale results"
runtimeChecks:
  channelAndDeviceSetup: "actual setup"
  permissionStates: "grant/deny/revoke/limited as applicable"
  sharingAndAccountIsolation: "observed results"
  updateAndInterruption: "durable data evidence"
disclosures:
  sdkAndPrivacyReview: "applicable review references"
decision:
  mandatoryGates: "CG-01..CG-16 with statuses"
  openFindings: "owner, scope, remediation"
  result: "GO / NO_GO / BLOCKED"
  limitations: "explicit unverified scope"
  authorizedOwner: "role/reference"
  recordedAtUtc: "actual timestamp"
~~~

Trong dossier thật, placeholders không được coi là evidence. Hash/reference cần resolve được trong hệ thống có quyền đọc phù hợp; status PASS cần observed cụ thể thay vì chỉ một checkbox.

## 23. Nhầm lẫn thường gặp và nguồn đối chiếu

### 23.1. Mười hai câu cần sửa cách hiểu

| Khẳng định dễ sai | Cách hiểu để kiểm đúng |
| --- | --- |
| Ký thành công nghĩa mọi quyền đều đúng | Ký và capability policy là hai gate riêng |
| Có CAMERA trong manifest là đã được cấp | Declaration và grant runtime khác nhau |
| Không có prompt nghĩa không có truy cập nhạy cảm | Nhiều lớp truy cập/SDK không suy ra từ prompt |
| Chỉ source manifest cần review | Final packaged manifest mới là actual của candidate |
| Có đủ required là PASS | Còn phải loại forbidden/excess và kiểm conditions |
| iOS capability luôn là một entitlement key | Có thể liên quan plist/resource/config khác |
| Profile và binary entitlements phải giống XML | Authorization semantics khác byte equality |
| Host có group thì extension tự có | Mỗi executable cần claims/authorization phù hợp |
| Usage description thay entitlement | Purpose string và claim có vai trò riêng |
| Privacy manifest là giấy phép truy cập | Disclosure không thay OS authorization |
| Background mode bảo đảm task chạy ngay | OS vẫn quyết định thời gian/tài nguyên |
| Static PASS bảo đảm không mất ảnh offline | Storage/lifecycle/update cần test độc lập |

Câu trả lời tốt luôn chỉ ra đang nói lớp nào, target nào, stage nào và evidence nào. Từ “permission” trong một error message không đủ để gán root cause khi chưa đọc ngữ cảnh.

### 23.2. Nguồn Android để tra đúng cơ chế

- [Permissions on Android](https://developer.android.com/guide/topics/permissions/overview): phân loại và workflow quyền truy cập.
- [Request runtime permissions](https://developer.android.com/training/permissions/requesting): check/request và xử lý denied/revoked.
- [Request special permissions](https://developer.android.com/training/permissions/requesting-special): kiểm và Settings flow riêng theo loại.
- [Manage manifest files](https://developer.android.com/build/manage-manifests): merge priorities, rules và truy origin.
- [apkanalyzer](https://developer.android.com/tools/apkanalyzer): inspection commands cho APK.
- [apksigner](https://developer.android.com/tools/apksigner): kiểm chữ ký APK và giới hạn thay đổi sau ký.
- [bundletool](https://developer.android.com/tools/bundletool): AAB/APK sets và đường kiểm phân phối.
- [Foreground service declarations](https://developer.android.com/develop/background-work/services/fgs/declare): điều kiện theo target/API.
- [Foreground service types](https://developer.android.com/develop/background-work/services/fgs/service-types): prerequisite của từng loại công việc.
- [Photo picker](https://developer.android.com/training/data-storage/shared/photo-picker): truy cập item được chọn và vòng đời access.
- [Setting up file sharing](https://developer.android.com/training/secure-file-sharing/setup-sharing): FileProvider và phạm vi tệp chia sẻ.

Khi triển khai, dùng tài liệu của toolchain/API target thực và kiểm chính sách Google Play áp dụng cho tính năng. Bài không đưa một target SDK deadline hay checklist store policy cố định cho mọi thời điểm.

### 23.3. Nguồn Apple để tra đúng lớp cấu hình

- [Diagnosing Issues with Entitlements](https://developer.apple.com/documentation/bundleresources/diagnosing-issues-with-entitlements): kiểm claims/capabilities qua các giai đoạn.
- [TN3125 — Provisioning Profiles](https://developer.apple.com/documentation/technotes/tn3125-inside-code-signing-provisioning-profiles): cấu trúc và authorization semantics của profile.
- [Provisioning profile updates](https://developer.apple.com/help/account/provisioning-profiles/provisioning-profile-updates/): thay đổi profile/format cần theo dõi.
- [Bundle Resources](https://developer.apple.com/documentation/bundleresources): phân biệt entitlements, Info.plist và privacy manifests.
- [Managing Info.plist values](https://developer.apple.com/documentation/bundleresources/managing-your-app-s-information-property-list): generated plist, build settings và localization.
- [UIBackgroundModes](https://developer.apple.com/documentation/bundleresources/information-property-list/uibackgroundmodes): cấu hình modes theo nền tảng.
- [Configuring background execution modes](https://developer.apple.com/documentation/xcode/configuring-background-execution-modes): mapping capability và background execution.
- [Entitlements Troubleshooting — archived TN2415](https://developer.apple.com/library/archive/technotes/tn2415/): tài liệu lưu trữ giúp hiểu lỗi lịch sử, cần đối chiếu hướng dẫn hiện hành.

Các trang chính thức có thể thay đổi nội dung, CLI hoặc điều kiện capability. Nguồn lưu trữ giúp hiểu cơ chế nhưng không được dùng làm bằng chứng mọi giới hạn/chính sách hiện tại vẫn như cũ. Nếu một entitlement managed/restricted chưa xác nhận được, giữ blocker thay vì đoán từ ví dụ.

### 23.4. Điều cần giữ khi rời bài học

Bản ký cần được kiểm ở **nội dung mà nó thực sự mang theo**: Android final manifests và component surface; iOS signed claims, plist, profile/resource authorization của từng executable ở đúng stage phân phối. Nội dung ấy phải khớp nhu cầu sản phẩm, không thiếu phần cần và không mang thêm phần không được duyệt.

Sau đó kiểm lần truy cập thực với grant, deny, revoke, limited/restricted và các gián đoạn liên quan. Người dùng có thể thay quyết định; OS có thể không cho thời gian chạy; nguồn ngoài có thể hết access. Một ứng dụng được chuẩn bị tốt giữ draft, originals và operation ownership trong những trạng thái ấy, đồng thời giải thích đường tiếp tục rõ ràng.

Kết quả review có giá trị khi gắn **artifact, target, stage, channel, policy, observed evidence và owner**. Nếu chưa có evidence, ghi đúng phần chưa biết. Một chữ ký hợp lệ, một trang project settings hoặc một tỷ lệ PASS cao không thay được chuỗi kiểm chứng này.
