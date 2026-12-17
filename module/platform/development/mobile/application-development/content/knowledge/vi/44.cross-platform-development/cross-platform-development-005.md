# Đánh giá hệ sinh thái plugin, mức bảo trì và chất lượng mã native

## Bối cảnh và kết quả học tập

Một đội có thể dựng màn hình đa nền tảng trong vài ngày nhưng mất nhiều tuần để sửa một plugin camera không giải phóng phiên chụp, một SDK định danh bị ngừng hỗ trợ hoặc một thư viện lưu trữ không mở được dữ liệu sau nâng cấp.
Số dòng Dart, TypeScript hay Kotlin dùng chung không phản ánh hết phần công việc đó.
Khi đưa plugin vào app, đội nhận thêm một chuỗi phụ thuộc, một nhịp phát hành và một phần mã native cùng tồn tại trong binary của mình.

Bài học thuộc chương **Giải pháp đa nền tảng** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời cân nhắc mức chia sẻ giữa các nền tảng.
Trọng tâm ở đây là **đánh giá nhà cung cấp mã, phiên bản đã phân phối, khả năng bảo trì và chất lượng implementation native**.
Khả năng một API có trên thiết bị và phương pháp đo startup, frame, bộ nhớ, kích thước được xem là đầu vào chuyên biệt; bài này không thay các phép kiểm đó.

Sau khi hoàn thành, học viên có thể:

1. Lập bản đồ plugin và dependency native thay vì chỉ liệt kê package trực tiếp.
2. Phân biệt tín hiệu phổ biến, bằng chứng tương thích, bằng chứng bảo trì và bằng chứng đúng đắn.
3. Gắn một nhận định với đúng package, phiên bản, commit, artifact và môi trường đã xem xét.
4. Đọc repository, issue, changelog và CI để ước lượng khả năng sửa lỗi, nâng toolchain và tiếp nhận đóng góp.
5. Review mã Kotlin/Java và Swift/Objective-C ở các điểm ownership, lifecycle, threading, lỗi, hủy tác vụ và dữ liệu.
6. Phát hiện chênh lệch giữa API chung đẹp mắt và implementation Android/iOS không đồng đều.
7. Thiết kế thử nghiệm tích hợp nhỏ để kiểm chứng rủi ro, bao gồm đường lỗi và tình huống bị gián đoạn.
8. Đưa ra lựa chọn dùng nguyên bản, nâng cấp, nhận hỗ trợ, sửa upstream, fork có thời hạn, thay thế hoặc tự triển khai.
9. Tính chi phí sở hữu với giả định công khai và xây lối thoát khi dependency trở thành điểm nghẽn.
10. Nộp hồ sơ quyết định có evidence, chủ sở hữu, giới hạn và thời điểm đánh giá lại.

Ứng dụng xuyên suốt là **Sổ Hiện Trường**, một sản phẩm giả định cho nhân viên ghi nhận kiểm tra thiết bị.
App có camera chứng từ, cơ sở dữ liệu offline, thông báo, xác thực và đồng bộ sau khi có mạng.
Các package mang tên `field_capture`, `field_store`, `FieldCaptureKit`, các số phiên bản và số liệu trong ví dụ đều do bài học đặt ra; chúng không mô tả hay đánh giá một thư viện thương mại có thật.
Mọi trạng thái kiểm thử minh họa là đề bài hoặc kết quả giả định, không phải kiểm thử đã chạy khi soạn tài liệu.

## 1. Một plugin thực sự mang gì vào ứng dụng?

### 1.1. Package, plugin, binding và SDK không đồng nghĩa

Một package thuần ngôn ngữ có thể chỉ cung cấp thuật toán, kiểu dữ liệu hoặc component.
Plugin mở rộng ứng dụng bằng implementation cho một hay nhiều nền tảng.
Binding nối code của framework với một thư viện có sẵn, còn SDK thường bao gồm API, binary, tài liệu, công cụ và điều khoản của một nhà cung cấp.
Một package ở lớp trên có thể chứa nhiều vai trò cùng lúc.

| Thành phần | Ví dụ giả định | Điều phải đánh giá |
|---|---|---|
| API dùng từ app | `field_capture` | Contract, kiểu lỗi, hành vi công khai |
| Interface nền tảng | `field_capture_platform_interface` | Tương thích giữa implementation |
| Implementation Android | `field_capture_android` | Kotlin/Java, lifecycle, dependency AAR |
| Implementation iOS | `field_capture_ios` | Swift/Objective-C, ownership, dependency framework |
| Native SDK | `FieldCaptureKit` | Phiên bản binary, nguồn gốc, quyền, lịch hỗ trợ |
| Công cụ build | Code generator, script cài đặt | Quyền thực thi, đầu vào và tính tái lập |
| Backend của SDK | Dịch vụ xử lý ảnh tùy chọn | Dữ liệu gửi đi, sự phụ thuộc mạng và hợp đồng |

Một API `capture()` trả `Future<String>` không cho biết ảnh đã được ghi bền vững chưa, đường dẫn còn dùng được sau khởi động lại không, callback có thể gọi hai lần không hoặc SDK có tải ảnh lên máy chủ ngoài hay không.
Những điều đó phải được giải thích bằng contract và kiểm implementation.

### 1.2. Chất lượng có nhiều lớp

Bốn câu hỏi cần trả lời riêng:

- **Hệ sinh thái:** Có đủ lựa chọn, tài liệu, người dùng có nhu cầu tương tự và người có thể sửa không?
- **Bảo trì:** Ai tiếp nhận lỗi, phát hành, cập nhật toolchain và xử lý rủi ro khi một người vắng mặt?
- **Mã native:** Implementation có đúng semantics Android/iOS, có giải phóng tài nguyên và bảo vệ dữ liệu không?
- **Phù hợp sản phẩm:** Các lớp trên có đáp ứng luồng, thiết bị, thời hạn và năng lực của đội này không?

Plugin có mã gọn nhưng chỉ một người có quyền phát hành vẫn có rủi ro vận hành.
Plugin được tổ chức lớn hỗ trợ nhưng luôn nâng OS tối thiểu vượt tập thiết bị của sản phẩm cũng có thể không phù hợp.
Điểm đánh giá phải gắn với bối cảnh thay vì dùng danh tiếng làm kết luận.

### 1.3. Đơn vị đánh giá là một phiên bản trong một đồ thị

Đánh giá “thư viện X tốt” quá rộng để tái kiểm.
Một hồ sơ hữu ích nói rõ:

```text
Candidate: field_capture 4.2.1 (giả định)
Package source: registry đã xác định
Repository: repository chính thức đã đối chiếu
Source revision: commit của release được xem
Native Android dependency: capture-core 7.3.0
Native iOS dependency: FieldCaptureKit 6.1.2
Consumer: Sổ Hiện Trường, build candidate FI-27
Framework/toolchain: giá trị thực trong hồ sơ đánh giá
Scope: chụp ảnh foreground, lưu offline, hủy khi rời màn
Decision: PENDING cho tới khi có đủ evidence
```

Hai app dùng cùng package version vẫn có thể resolve native dependencies khác nhau nếu manifest dùng dải version rộng hoặc build script tải một file “latest”.
Vì thế, package lockfile ở lớp Dart/JavaScript chưa chứng minh toàn bộ đồ thị native đã cố định.
Một bản sửa trên nhánh chính chưa chắc đã nằm trong artifact mà app tải về.

### 1.4. Ranh giới trách nhiệm không dừng ở maintainer

Maintainer quyết định và cung cấp release của họ.
Đội app quyết định nhận release nào, kiểm chứng ở đâu và hỗ trợ người dùng thế nào.
Không thể dùng câu “SDK bên thứ ba gây ra” để thay hồ sơ quản lý dependency của chính sản phẩm.
Nếu plugin quản lý ảnh, token hoặc dữ liệu offline, sai sót của nó vẫn xuất hiện như sai sót của app đối với người dùng.

Apple nhấn mạnh nhà phát triển ứng dụng chịu trách nhiệm với mã SDK được đưa vào app và cần hiểu thực hành thu thập, sử dụng dữ liệu của SDK.
Tài liệu đó cũng mô tả privacy manifest và yêu cầu chữ ký áp dụng cho các SDK thuộc phạm vi được liệt kê; phải kiểm danh sách và trường hợp phân phối cụ thể tại thời điểm nộp app.
[Apple — Third-party SDK requirements](https://developer.apple.com/support/third-party-SDK-requirements/)

## 2. Bắt đầu từ hồ sơ nhu cầu và giới hạn đọc được

### 2.1. Viết dependency brief trước khi mở bảng xếp hạng

Với Sổ Hiện Trường, yêu cầu “cần plugin camera” nên được chuyển thành brief có thể kiểm:

| Trường | Ví dụ của tình huống |
|---|---|
| Luồng bắt buộc | Chụp chứng từ, xác nhận, lưu vào phiếu offline |
| Platform | Android và iOS trong support matrix của app |
| Đầu ra | File thuộc quyền quản lý app, metadata rõ, không chỉ URI tạm |
| Gián đoạn | User hủy, rời màn, chuyển nền, process mất trước khi app nhận kết quả |
| Dữ liệu | Ảnh có thể chứa thông tin cá nhân; không gửi vendor mặc định |
| Quyền sở hữu | File phải được gắn với phiếu và tài khoản đang hoạt động |
| Ràng buộc build | Cả debug và release; CI sạch phải resolve được |
| Ràng buộc hỗ trợ | Có người Android/iOS có thể đọc và sửa phần tích hợp |
| Lối thoát | Có adapter để thay plugin mà không đổi mọi màn hình |

Brief không cần bao trùm mọi trường hợp của camera SDK.
Nó phải đủ cụ thể để loại một candidate thiếu chức năng cốt lõi và đủ nhỏ để một thử nghiệm có thể trả lời.
Nếu yêu cầu chỉ là chọn một ảnh từ người dùng, một SDK camera đầy đủ có thể làm dependency tree lớn hơn nhu cầu.

### 2.2. Tách điều bắt buộc và điều ưu tiên

Điều bắt buộc là gate: thiếu nó thì candidate chưa được chấp nhận trong phạm vi đó.
Điều ưu tiên giúp so các candidate đã qua gate.
Không nên chuyển một yêu cầu bắt buộc thành trọng số nhỏ để tổng điểm trông cao.

Ví dụ gate của nhóm:

1. Được phép sử dụng và phân phối theo quy trình của tổ chức.
2. Có artifact Android/iOS phù hợp support matrix đã công bố.
3. Không có lỗi đã biết gây mất ảnh được xác nhận hoặc đọc chéo tài khoản.
4. Có thể resolve lại trong CI từ nguồn được kiểm soát.
5. Có chủ sở hữu nội bộ cho dependency quan trọng.

Ví dụ ưu tiên: tài liệu tốt, API typed, thời gian build hợp lý, migration guide rõ, ít workaround trong consumer.
“Có chủ sở hữu” không có nghĩa người đó phải tự viết mọi SDK; nó nghĩa là có người chịu trách nhiệm điều tra, nâng cấp, liên hệ hỗ trợ hoặc thay thế.

### 2.3. Ghi điều chưa biết trước khi chấm điểm

Một ô trống thường bị hiểu thành “chắc ổn”.
Dùng trạng thái rõ ràng:

| Trạng thái | Ý nghĩa trong hồ sơ |
|---|---|
| `VERIFIED` | Có evidence phù hợp phạm vi và còn hiệu lực |
| `CLAIMED` | Tài liệu hoặc maintainer nói có, chưa được nhóm xác minh |
| `UNKNOWN` | Chưa có dữ kiện đủ để kết luận |
| `FAILED` | Evidence cho thấy không đáp ứng điều kiện |
| `NOT_APPLICABLE` | Không thuộc phạm vi; có lý do cụ thể |
| `NOT_RUN` | Có phép thử dự kiến nhưng chưa thực thi |

`UNKNOWN` và `FAILED` khác nhau về hiểu biết nhưng có thể cùng chặn release khi liên quan đến gate.
Ví dụ chưa biết SDK có gửi ảnh đi hay không thì chưa thể đánh dấu dữ liệu ở lại thiết bị.
Không tự chuyển UNKNOWN thành N/A để giảm mẫu số của scorecard.

### 2.4. Gắn câu hỏi với phép kiểm nhỏ nhất đủ sức trả lời

Một câu hỏi nguồn gốc artifact cần đối chiếu package phát hành và repository; unit test UI không trả lời được.
Một câu hỏi callback sau dispose cần kiểm native ownership và thử chuỗi hủy; số commit không trả lời được.
Một câu hỏi nâng Xcode có làm build fail cần build matrix phù hợp; việc xem README là bước khởi đầu.

Hồ sơ nên ghi cả **bằng chứng hiện có** và **bằng chứng cần thêm**.
Điều này giữ thử nghiệm tập trung và giúp người tiếp nhận hiểu vì sao candidate đang HOLD.
Không dùng thời lượng PoC như bằng chứng: “đã dành hai ngày xem” không nói câu hỏi nào đã được giải quyết.

## 3. Lập bản đồ hệ sinh thái trước khi chọn một package

### 3.1. Lựa chọn thay thế rộng hơn kết quả tìm kiếm

Một nhu cầu có thể được đáp ứng bằng:

- API do framework cung cấp trực tiếp.
- Plugin được nhóm framework hoặc cộng đồng duy trì.
- Wrapper mỏng quanh native SDK có nhà cung cấp hỗ trợ.
- Gọi API native trong adapter nội bộ.
- Giữ một màn hình native, chia sẻ domain và dữ liệu.
- Thay luồng sản phẩm để dùng system UI hoặc cơ chế ít phụ thuộc hơn.

Không tự viết native chỉ vì plugin có issue mở.
Cũng không tự thêm plugin vì một ví dụ trên mạng chỉ có ba dòng tích hợp.
So sánh chi phí của các phương án thực sự đáp ứng cùng brief.

### 3.2. Hệ sinh thái có chiều sâu hay chỉ có nhiều tên?

Mười package có thể cùng fork từ một repository bị bỏ dở.
Nhiều wrapper có thể cùng phụ thuộc một native SDK đóng mà vendor đã ngừng hỗ trợ.
Ngược lại, một package có ít người dùng nhưng có hai implementation độc lập, tài liệu tốt và chủ sở hữu rõ có thể giảm rủi ro hơn số lượng lựa chọn bề mặt.

| Tín hiệu | Câu hỏi tiếp theo |
|---|---|
| Nhiều package cùng chức năng | Chúng độc lập hay chỉ là fork không phát hành? |
| Nhiều tutorial | Tutorial dùng version nào, có còn build được không? |
| Một tổ chức bảo trợ | Họ có phát hành và sửa phần native đang dùng không? |
| Cộng đồng lớn | Có người dùng cùng OS, dữ liệu và lifecycle như app này không? |
| Có dịch vụ trả phí | Phạm vi hỗ trợ có bao gồm wrapper và hai platform không? |
| Có nhiều contributor | Ai thật sự review native code và ai có quyền release? |

Một bản đồ hệ sinh thái tốt chỉ ra cả tập trung rủi ro.
Nếu ba ứng viên đều dùng cùng engine OCR, đổi wrapper sẽ không thoát lỗi của engine.
Đây là lý do cần truy vết tới dependency cuối thay vì dừng ở tên trên registry.

### 3.3. Khả năng thay thế phải được chứng minh

“Có plugin khác” chưa phải lối thoát.
Phải kiểm model dữ liệu, đường dẫn file, định dạng database, error contract, hành vi hủy và migration.
Plugin thay thế có thể dùng cùng backend nhưng khác dữ liệu local, khiến người dùng phải đăng nhập hoặc tải lại toàn bộ dữ liệu.

Với camera, khả năng thay thế tương đối cao nếu domain chỉ giữ `AttachmentId`, MIME type và đường dẫn file đã nhập vào vùng app quản lý.
Nó thấp nếu mọi màn hình truyền native object hoặc dùng nguyên error enum riêng của plugin.
Với database mã hóa, cần tính cả định dạng file, key derivation, transaction semantics và quy trình xuất dữ liệu.

### 3.4. Khác biệt của Flutter, React Native và Kotlin Multiplatform

Flutter có thể tách plugin thành API hướng app, platform interface và package implementation từng nền tảng.
Đánh giá package tổng là chưa đủ nếu Android/iOS implementation được phát hành riêng.
Cần xem tổ hợp version thực resolve trong app.
[Flutter — Developing packages and plugins](https://docs.flutter.dev/packages-and-plugins/developing-packages)

React Native phân biệt native module không có UI và native component hiển thị native view.
Tài liệu hiện hành mô tả các API legacy là deprecated và nêu các lựa chọn nâng thư viện, đổi thư viện hoặc port sang Turbo Native Modules/Fabric; interop có thể giúp một số thư viện cũ chạy nhưng không thay bằng chứng tương thích của dự án.
[React Native — Native Platform](https://reactnative.dev/docs/native-platform)

Với Kotlin Multiplatform, tên “multiplatform” phải được kiểm theo target và variant được xuất bản.
Một common API có thể dùng implementation khác nhau ở Android và iOS, hoặc chỉ công bố metadata mà target consumer cần không được phát hành.
Hồ sơ cần nêu rõ Android artifact, Apple framework hoặc cách tích hợp iOS mà app thực sử dụng.

### 3.5. Kết quả của vòng sàng lọc

Một vòng sàng lọc nên kết thúc bằng danh sách ngắn khoảng vài ứng viên có lý do giữ hoặc loại.
Không cần review toàn bộ source của mọi package tìm thấy.
Ghi nguyên nhân loại theo brief: không có target cần thiết, không rõ license, không có release artifact, dữ liệu gửi đi không thể tắt hoặc không đáp ứng lối thoát.

```text
Ứng viên A: giữ để kiểm source; có hai implementation và release phù hợp.
Ứng viên B: loại trong scope này; chỉ có Android artifact.
Ứng viên C: HOLD; native SDK đóng, chưa có tài liệu về lưu ảnh.
Adapter nội bộ: giữ làm phương án chi phí để so sánh, chưa chọn.
```

Không gọi một thư viện “kém chất lượng” chỉ vì nó không phục vụ use case này.
Kết luận phạm vi hẹp chính xác hơn và công bằng với maintainer.

## 4. Hồ sơ bằng chứng và tính truy vết

### 4.1. Một claim cần nơi kiểm chứng cụ thể

Câu “đã hỗ trợ hủy tác vụ” cần đường tới code hoặc test và chỉ ra hủy nghĩa gì.
Nếu native operation tiếp tục ghi file nhưng ngừng callback, đó khác với dừng native operation và xóa file tạm.
Bằng chứng càng gần hành vi thực thì độ tin cậy càng cao.

| Mã evidence | Claim | Nguồn | Giới hạn |
|---|---|---|---|
| EV-01 | Android không giữ Activity sau detach | Source tại release commit | Chưa kiểm mọi branch lỗi |
| EV-02 | iOS gọi completion tối đa một lần | Test deterministic + review | Chưa chứng minh vendor binary |
| EV-03 | Artifact chứa sửa lỗi ảnh tạm | Diff package phát hành | Cần regression trên app host |
| EV-04 | SDK không gửi ảnh mặc định | Config/docs + quan sát thử nghiệm | Không thay kiểm soát pháp lý/dữ liệu |
| EV-05 | Release resolve lại được | CI sạch, đồ thị dependency lưu | Chỉ đúng môi trường đã ghi |

Đừng coi mọi bằng chứng có sức nặng ngang nhau.
README là nguồn mô tả ý định; source cho thấy cách triển khai; test cho thấy một tập tình huống; artifact và app host cho thấy phần đã được phân phối có hoạt động trong môi trường cụ thể.
Chúng bổ sung cho nhau.

### 4.2. Repository không luôn đồng nhất với package phát hành

Package có thể loại file, chứa mã sinh, dùng binary tải riêng hoặc được build từ commit không ghi trong tag.
Tag cũng có thể được chỉnh lại nếu quy trình không bảo vệ.
Vì vậy lưu digest của artifact, version registry và source revision là cách giúp nhóm đối chiếu về sau.

Nếu không xác định được quan hệ giữa source và binary, ghi rõ **SOURCE_ARTIFACT_MAPPING=UNKNOWN**.
Với dependency quan trọng, có thể yêu cầu vendor cung cấp provenance hoặc build lại từ source trong phạm vi license cho phép.
Một checksum xác nhận bạn đang nhìn cùng byte; nó không tự chứng minh các byte đó an toàn hay đúng chức năng.

### 4.3. Evidence có thời hạn và điều kiện

Một test pass với plugin cũ và OS cũ không tự áp dụng cho phiên bản mới.
Ghi các trigger khiến evidence phải xem lại:

1. Thay major/minor version của plugin hoặc native SDK theo mức ảnh hưởng.
2. Nâng framework, runtime, renderer hoặc cấu hình kiến trúc.
3. Nâng SDK build, compiler, AGP, Kotlin, Xcode, Swift hoặc deployment settings.
4. Thêm quyền, endpoint, binary hoặc thay quy trình phát hành.
5. Thay use case: từ foreground sang background, từ file tạm sang dữ liệu bền vững.
6. Có sự cố, advisory hoặc thay đổi người sở hữu package.

Không cần chạy lại tất cả kiểm thử cho mọi thay đổi tài liệu.
Cần phân tích diff để chọn bằng chứng nào còn hiệu lực và phần nào bị vô hiệu.

### 4.4. Mẫu sổ quyết định có thể tiếp nhận

```yaml
evaluation_id: FI-DEP-027
candidate: field_capture
candidate_version: 4.2.1
scope: capture-confirm-import-attachment
source_revision: RECORD_RELEASE_COMMIT
artifact_digest: RECORD_ACTUAL_DIGEST
native_graph: RECORD_GRAPH_REFERENCE
criticality: core_workflow
maintainer_evidence: EV-MAINT-01
native_review: EV-ANDROID-01, EV-IOS-01
integration_evidence: NOT_RUN
known_unknowns:
  - vendor completion behavior after cancellation
internal_owner: mobile-media-owner
decision: HOLD
revisit_trigger: integration evidence available
```

Mẫu trên minh họa nội dung, không yêu cầu lưu đúng YAML.
Tên người hoặc nhóm phải thay bằng chủ sở hữu thực trong dự án; placeholder không phải đã phân công.
Một quyết định đủ tốt cho người tiếp nhận phải giải thích cả **vì sao chọn** và **điều gì sẽ khiến lựa chọn thay đổi**.
## 5. Đọc mức bảo trì bằng dữ liệu thay vì đếm commit

### 5.1. Hoạt động không đồng nghĩa khả năng hỗ trợ

Một bot cập nhật dependency mỗi ngày tạo rất nhiều commit nhưng không chứng minh có người hiểu lifecycle iOS.
Một thư viện nhỏ ổn định có thể ít commit trong nhiều tháng mà vẫn phù hợp nếu API không thay đổi, CI còn hoạt động và lỗi quan trọng được xử lý.
Không đặt quy tắc “không release trong 90 ngày là bỏ hoang” như một chân lý chung.
Cần hỏi loại biến động mà thư viện phải theo kịp.

Camera, Bluetooth, thanh toán hoặc xác thực thường chịu thay đổi platform và SDK vendor nhiều hơn một hàm chuyển đổi chuỗi thuần túy.
Thư viện chỉ cần cập nhật khi có lý do, nhưng maintainer phải có khả năng phản ứng khi lý do xuất hiện.
Một bản phát hành mới chỉ đổi README không giải quyết lỗi crash được báo trước đó.

### 5.2. Xem cửa sổ thời gian có ý nghĩa

Chọn cửa sổ có thể giải thích, ví dụ 12 tháng gần thời điểm đánh giá cho dependency chịu biến động lớn.
Ghi ngày bắt đầu, ngày kết thúc và loại dữ liệu được đưa vào.
Không trộn thời gian đầu repository hoạt động rất sôi nổi với ba năm gần đây không còn người release rồi lấy trung bình toàn lịch sử.

| Quan sát | Cách đọc hữu ích | Cạm bẫy |
|---|---|---|
| Số release | Có bản sửa đến tay consumer không? | Nhiều prerelease không đồng nghĩa stable |
| Khoảng cách release | Có phù hợp tốc độ thay đổi platform? | Release đều nhưng không chứa fix quan trọng |
| Thời gian triage | Maintainer có xác nhận và phân loại lỗi? | Bot auto-reply bị tính như phản hồi kỹ thuật |
| Thời gian merge | Bản sửa có được review? | Merge nhanh nhưng không kiểm hai target |
| Thời gian từ merge đến release | Fix có bị kẹt nhiều tháng không? | Nhìn PR merged rồi coi consumer đã được sửa |
| Người phát hành | Có dự phòng khi một người vắng? | Contributor count bị nhầm với release access |

Nếu không lấy được đủ dữ liệu, mô tả định tính có evidence tốt hơn một chỉ số chính xác giả.
Ví dụ “ba lỗi crash có reproducer trong sáu tháng chưa có phản hồi kỹ thuật” cụ thể hơn “maintenance score 62”.

### 5.3. Phân loại issue trước khi tính

Issue có thể là câu hỏi sử dụng, feature request, bug có reproducer, duplicate, lỗi ngoài phạm vi hoặc báo cáo an ninh.
Đếm tổng issue mở không nói backlog sửa lỗi lớn đến đâu.
Một dự án công khai thân thiện có thể nhận nhiều issue hơn một SDK đóng vì người dùng có nơi để báo.

Với mẫu review, chọn có chủ ý:

- Một lỗi crash Android và một lỗi crash iOS gần đây.
- Một lỗi dữ liệu hoặc migration nếu thư viện quản lý dữ liệu.
- Một lỗi do nâng toolchain hoặc framework architecture.
- Một PR từ người ngoài để xem cách review.
- Một issue đã đóng nhưng chưa thấy release chứa fix.
- Một issue cũ chưa xử lý để hiểu giới hạn phạm vi.

Ghi nguyên tắc lấy mẫu trước khi kết luận.
Không chọn duy nhất issue được xử lý rất nhanh để đại diện toàn bộ mức hỗ trợ.
Nếu package không có issue công khai, tìm quy trình vendor support và bằng chứng hỗ trợ phù hợp thay vì gán điểm 0 ngay.

### 5.4. Định nghĩa các mốc thời gian

```text
reported_at       : báo cáo đủ thông tin được tiếp nhận
technical_ack_at  : người có trách nhiệm phản hồi có nội dung kỹ thuật
reproduced_at     : xác nhận tái hiện hoặc đủ evidence để chẩn đoán
fix_merged_at     : bản sửa vào nhánh được quản lý
released_at       : artifact chứa sửa lỗi đã phát hành
consumer_ready_at : app xác nhận tích hợp bản sửa trong scope của mình
```

“First response” có thể chỉ là lời cảm ơn.
Đối với lập kế hoạch sửa P0, `technical_ack_at` và `released_at` hữu ích hơn thời gian bot gắn label.
Đối với capacity nội bộ, `consumer_ready_at` cho biết còn bao nhiêu công việc sau khi upstream release.

Không lấy issue chưa đóng làm “resolution time bằng 0”.
Nó là quan sát chưa có kết quả hoàn tất; phải báo riêng số lượng và tuổi backlog.
Nếu chỉ tính các issue đã giải quyết, bạn đang xem nhóm đã sống sót qua quy trình xử lý, có thể bỏ mất các vấn đề khó nhất.

### 5.5. Bus factor cần hiểu theo quyền và kiến thức

Một repository có 50 contributors nhưng chỉ một người hiểu iOS binary và có token registry vẫn có điểm nghẽn.
Hỏi ai có thể làm từng việc:

| Năng lực | Người/nhóm cần xác định |
|---|---|
| Review Kotlin/Java | Có người hiểu Android lifecycle và build |
| Review Swift/Objective-C | Có người hiểu ARC, delegate và app host |
| Sửa native SDK integration | Có quyền tiếp cận docs/binary/vendor support |
| Chạy CI và ký release | Có quy trình và quyền dự phòng |
| Publish registry | Có quản lý tài khoản và khôi phục quyền |
| Tiếp nhận advisory | Có kênh riêng và người chịu trách nhiệm |
| Bàn giao | Có tài liệu, fixture và lịch sử quyết định |

Không yêu cầu maintainer công khai bí mật hoặc tài khoản nội bộ.
Điều cần biết là mô hình bảo đảm tiếp tục hoạt động, không phải danh sách thông tin nhạy cảm.
Một tổ chức có quy trình release dự phòng rõ thường đáng tin hơn một logo tổ chức trên trang chủ không kèm hoạt động thực.

### 5.6. Chất lượng review quan trọng hơn tốc độ merge

Một PR sửa crash bằng cách bắt mọi exception rồi trả `null` có thể làm app ngừng crash nhưng che mất dữ liệu.
Review tốt hỏi nguyên nhân, phạm vi platform, tác động backward compatibility và regression case.
Quan sát xem reviewer có yêu cầu test đường lỗi hoặc xác nhận release behavior không.

Dấu hiệu đáng chú ý:

1. PR thay native lifecycle được người hiểu nền tảng xem.
2. Breaking change có migration note và lý do.
3. Fix có test hoặc kế hoạch xác minh phù hợp, không chỉ ảnh chụp demo.
4. Contributor nhận phản hồi có thể hành động được.
5. Maintainer không phát hành hotfix chưa rõ nguồn gốc chỉ để đóng issue nhanh.

Đây là đánh giá chất lượng quy trình, không phải chấm đạo đức người bảo trì.
Dự án cộng đồng có thể không cung cấp SLA; nếu sản phẩm cần SLA, đội phải tự bố trí hoặc mua phạm vi hỗ trợ thích hợp.

### 5.7. Changelog cần mô tả tác động consumer

Một mục “bug fixes” không đủ cho dependency giữ dữ liệu offline.
Nhóm cần biết lỗi nào được sửa, platform nào ảnh hưởng, có thay schema hoặc quyền không và có cần thay code consumer không.
Đọc diff khi changelog không đủ, rồi ghi giới hạn của việc đọc.

Nếu major version chỉ phản ánh API ngôn ngữ chung, native binary bên trong vẫn có thể nâng major độc lập.
Nếu patch version thay deployment target, app có thể mất tập thiết bị dù API chung không đổi.
Không dựa hoàn toàn vào SemVer để quyết định mức kiểm thử; dùng diff thực và contract của dự án.

### 5.8. Mẫu tổng kết bảo trì có điều kiện

```text
Trong cửa sổ 01/01–31/12 của tình huống giả định:
- Có 4 stable releases, 2 người thực hiện release.
- 3/4 lỗi có reproducer được phản hồi kỹ thuật trong 3 ngày.
- Một lỗi iOS đã merge nhưng chưa có artifact phát hành sau 28 ngày.
- CI công khai build Android và iOS simulator, chưa thấy device test.
- Hai PR native được review bởi các maintainer khác nhau.
Kết luận: có hoạt động bảo trì; rủi ro hiện tại tập trung ở độ trễ release iOS.
Không kết luận: có SLA 3 ngày hoặc đã kiểm mọi thiết bị.
```

Một kết luận có giới hạn giúp đội đưa quyết định ngân sách.
Nếu chỉ nói “active”, người quản lý không biết phải dành effort cho bản vá tạm hay chờ upstream.

## 6. Đồ thị phụ thuộc native và sự tập trung rủi ro

### 6.1. Vẽ theo artifact được resolve

Sơ đồ khai báo chưa chắc là đồ thị cuối cùng.
Version resolution có thể nâng một thư viện dùng chung, áp dụng BOM, constraint, override hoặc chọn variant khác theo target.
Xem cả declaration và output của resolver.

```mermaid
flowchart TD
    App["Sổ Hiện Trường"] --> P["field_capture 4.2.1"]
    App --> Q["field_scan 2.8.0"]
    P --> A["Android capture-core 7.3.0"]
    P --> I["iOS FieldCaptureKit 6.1.2"]
    Q --> C["Android vision-core 5.0.0"]
    Q --> J["iOS FieldVisionKit 3.4.0"]
    A --> X["codec-native 2.1.0"]
    C --> X
    I --> Y["vendor-network runtime"]
    J --> Y
```

Đây là đồ thị giả định.
Hai plugin cùng cần `codec-native` khiến thay version của một plugin có thể tác động plugin kia.
Hai framework iOS cùng đóng gói một runtime cũng có thể gây xung đột symbol hoặc tăng chi phí cập nhật, tùy cách đóng gói và link.
Cần kiểm artifact thật trước khi kết luận có duplicate.

### 6.2. Câu hỏi ở từng cạnh đồ thị

Mỗi cạnh là một điều kiện phụ thuộc:

- Ai khai báo dependency và version range?
- Artifact được lấy từ registry, Maven, Git, URL vendor hay file local?
- Có checksum, chữ ký hoặc provenance nào để đối chiếu?
- Package có tái đóng gói code khác mà không thể hiện trong manifest không?
- Consumer có thể điều khiển version mà không phá contract không?
- Dependency cần mạng hoặc credentials lúc build hay runtime?
- Native binary có source tương ứng hoặc support channel không?

Không mặc định mọi cạnh là không an toàn.
Mục tiêu là biết một thay đổi đi qua những bộ phận nào và ai có thể sửa nó khi xảy ra lỗi.
Đặc biệt chú ý script tải binary trong lúc build vì resolver chính có thể không ghi file đó vào lockfile của mình.

### 6.3. Lệnh quan sát dành cho dự án thực

Các lệnh sau là ví dụ để người học áp dụng trong checkout được phép, không phải bằng chứng đã chạy trong bài:

```powershell
# Android: xem đồ thị của đúng variant release.
.\gradlew.bat :app:dependencies --configuration releaseRuntimeClasspath

# Điều tra vì sao một native dependency có version cuối cùng đó.
.\gradlew.bat :app:dependencyInsight `
  --configuration releaseRuntimeClasspath `
  --dependency codec-native

# Flutter/Dart: đồ thị lớp package, cần xem thêm native resolver.
flutter pub deps

# NPM: xem một nhánh dependency trong ứng dụng React Native.
npm ls field-capture --all
```

Tên configuration có thể khác theo flavor, target hoặc cấu trúc dự án.
Nếu Gradle báo không có configuration, chọn đúng tên từ dự án thay vì đổi sang một configuration bất kỳ chỉ vì lệnh chạy được.
Với iOS, xem lockfile/resolution output của cơ chế tích hợp thực dùng, Podspec/Package manifest và binary cuối được link.
Không suy iOS graph từ Android graph.

### 6.4. Pin, lock và verify giải quyết ba câu hỏi khác nhau

| Biện pháp | Câu hỏi chính | Không tự bảo đảm |
|---|---|---|
| Pin version | Khai báo muốn một version cụ thể nào? | Transitive graph không đổi |
| Lock resolution | Resolver đã chọn version nào trong graph? | Artifact không bị thay byte |
| Verify checksum/signature | Byte/nguồn có phù hợp tập đã tin cậy? | Không có bug hoặc hành vi độc hại |
| Lưu artifact có kiểm soát | Có thể lấy lại artifact khi nguồn gián đoạn? | Được phép redistribute mọi thứ |
| Review source và thử nghiệm | Hành vi có đáp ứng scope? | Không tồn tại lỗi ngoài tập đã kiểm |

Gradle dependency locking lưu trạng thái các version đã resolve để những lần sau dùng cùng tập version cho cấu hình được quản lý.
Đây là cơ chế quản lý graph, không thay dependency verification hoặc kiểm tra hành vi.
[Gradle — Locking versions](https://docs.gradle.org/current/userguide/dependency_locking.html)

Dependency verification có thể kiểm artifact bằng checksum và chữ ký theo cấu hình tin cậy.
Việc sinh metadata ban đầu từ một máy đang lấy artifact không đáng tin rồi chấp nhận ngay có thể chỉ “đóng dấu” byte sai; cần xác minh nguồn và review metadata trước khi đưa vào quy trình.
[Gradle — Dependency verification](https://docs.gradle.org/current/userguide/dependency_verification.html)

### 6.5. Version catalog không tự là lockfile

Version catalog giúp tập trung tên và version khai báo trong Gradle.
Một entry có version cụ thể vẫn có thể kéo transitive dependency được resolver chọn theo constraint khác.
Một BOM cũng có vai trò căn chỉnh version trong họ thư viện, không thay toàn bộ provenance của artifact.

Android khuyến nghị quản lý dependency rõ ràng và tránh version động vì có thể tạo cập nhật ngoài dự kiến và khó resolve xung đột.
Khi xem plugin, cần tìm cả những version động nằm trong build script native của plugin, không chỉ build script của app.
[Android — Add build dependencies](https://developer.android.com/build/dependencies)

### 6.6. SDK đóng cần bộ bằng chứng khác

Không có source không đồng nghĩa SDK không thể dùng.
Nhưng đội không thể thay review source bằng tuyên bố “vendor lớn nên tin”.
Cần biết support matrix, lịch hỗ trợ, release notes, chính sách lỗi, dữ liệu truy cập, quyền phân phối và cách nhận bản sửa.

Với binary quan trọng, hồ sơ nên có:

1. Artifact chính xác và nguồn lấy được kiểm soát.
2. Tài liệu API, lifecycle, threading và các giới hạn đã biết.
3. Tuyên bố dữ liệu và cấu hình thu thập phù hợp use case.
4. Evidence build, link, runtime trên target của app.
5. Cách symbolicate crash hoặc liên hệ người có symbol cần thiết.
6. Cách nhận hỗ trợ khi OS/toolchain mới làm lỗi.
7. Khả năng tắt hoặc thay SDK mà bảo toàn dữ liệu của app.

Nếu vendor yêu cầu gửi ảnh thật để chẩn đoán, đội cần dùng fixture đã được phép hoặc quy trình dữ liệu phù hợp.
Không đưa dữ liệu người dùng vào ticket công khai chỉ để làm reproducer nhanh hơn.

### 6.7. Điểm tập trung cần được ghi riêng

Một thư viện codec duy nhất được sáu plugin dùng có thể là dependency quan trọng hơn từng wrapper.
Một token registry duy nhất hoặc URL tải binary không có mirror có thể trở thành điểm nghẽn phát hành.
Bản đồ rủi ro nên nêu các nút dùng chung, không chỉ xếp hạng từng package độc lập.

Khi một advisory ảnh hưởng nút chung, phải truy vết mọi đường tới app.
Đổi một plugin sang wrapper khác nhưng vẫn dùng cùng binary bị ảnh hưởng không phải đã xử lý nguyên nhân.
Giải pháp có thể là nâng shared dependency, cô lập feature hoặc thay engine, tùy contract.

## 7. Xác thực tương thích build và artifact

### 7.1. “Build được” cần ghi build nào

Debug trên laptop có cache khác release trong CI sạch.
Simulator khác device, một flavor khác flavor enterprise và một architecture khác architecture được phân phối.
Đánh giá plugin phải chỉ rõ target và artifact sẽ được dùng.

| Lớp | Android cần ghi | iOS cần ghi |
|---|---|---|
| Toolchain | JDK, Gradle, AGP, Kotlin/NDK nếu có | Xcode, Swift, SDK build |
| Support floor | minSdk và các điều kiện plugin yêu cầu | Deployment target và thiết bị hỗ trợ |
| Cấu hình | Flavor, build type, shrink/minify | Configuration, signing, link options |
| Native artifact | AAR, `.so`, ABI | Framework/XCFramework, platform variant |
| Generator | Phiên bản, schema, output | Phiên bản, schema, output |
| Resolver | Repository và resolved graph | CocoaPods/SPM/cơ chế khác thực dùng |

Không đưa một matrix quá lớn không thể duy trì vào hồ sơ rồi bỏ trống mọi ô.
Bắt đầu từ môi trường production hiện tại và lần nâng gần nhất đã có kế hoạch.
Thêm trục khi rủi ro source/artifact cho thấy cần thiết.

### 7.2. Kiểm artifact đã phân phối thay vì thư mục ví dụ

Example app có thể dùng path dependency tới source trong repository, còn consumer tải package trên registry.
Ví dụ pass không chứng minh file iOS cần thiết đã được đưa vào package publish.
Build phải thực hiện cả trường hợp cài từ nguồn phân phối thật trong một app host nhỏ.

Các lỗi thường gặp:

- File generated có trong máy maintainer nhưng bị loại khỏi package.
- Android resource hoặc consumer ProGuard rule thiếu trong AAR.
- Podspec trỏ branch thay vì release bất biến.
- SPM manifest tải binary khác version README.
- Script yêu cầu một biến môi trường bí mật không được tài liệu hóa.
- Package chỉ được thử với path override nên dependency constraint sai không lộ.

Một integration test consumer cần dùng đúng cơ chế cài đặt mà app sử dụng.
Không sửa trực tiếp cache package của developer để tạo kết quả pass không thể tái lập.

### 7.3. Architecture không chỉ là tên CPU

Trên Apple platforms, `arm64` cho simulator và `arm64` cho thiết bị là các platform variant khác nhau.
Không kết luận một framework hỗ trợ simulator chỉ vì có slice ghi arm64.
Kiểm thông tin bundle/platform và thử link đúng target.

XCFramework được dùng để đóng gói các variant framework/library cho nhiều nền tảng hoặc môi trường build.
Khi đánh giá, kiểm những variant app thực cần thay vì xem kích thước file tổng.
[Apple — Creating a multiplatform binary framework bundle](https://developer.apple.com/documentation/xcode/creating-a-multiplatform-binary-framework-bundle)

Với Android native code, ABI mà sản phẩm phân phối phải có thư viện phù hợp.
Một Java/Kotlin wrapper vẫn có thể mang C/C++ binary bên dưới.
Nếu thiếu ABI, lỗi có thể chỉ xuất hiện lúc load thư viện trên nhóm thiết bị cụ thể.

### 7.4. Shrinker và linker làm lộ contract ẩn

Android release có thể loại hoặc đổi tên class mà vendor truy cập bằng reflection.
iOS linker có thể làm lộ cấu hình thiếu symbol hoặc cách nhúng framework sai.
Không khắc phục bằng cách giữ toàn bộ code vĩnh viễn nếu chưa biết phần nào cần giữ.

Hỏi plugin có đóng gói consumer rules phù hợp không, example có chạy release không và issue có nhắc lỗi chỉ khi minify không.
Nếu workaround yêu cầu consumer thêm rule rộng, ghi phạm vi và lý do; sau đó thu hẹp khi có evidence.
Một rule làm app build pass chưa chứng minh runtime path đã được gọi.

### 7.5. Build sạch để kiểm sự phụ thuộc ngầm

Một lần build từ môi trường sạch giúp phát hiện binary chỉ nằm trong cache, file cấu hình ngoài repository và URL đã mất.
Nó không đòi xóa máy developer; dùng runner hoặc workspace được chuẩn hóa.
Lưu output resolver và artifact digest có liên quan.

```text
Precondition:
  Dùng repository state và lockfiles đã ghi.
  Toolchain, credentials scope và registry sources được khai báo.
Actions:
  Resolve dependencies từ nguồn được phép.
  Build consumer release cho Android và iOS target cần thiết.
  Chạy smoke của method/event trọng yếu.
Expected:
  Không cần sửa cache, tải file thủ công hoặc dùng branch latest ngoài hồ sơ.
Evidence:
  Build logs đã che credentials, resolved graph, artifact IDs.
```

Nếu build phụ thuộc dịch vụ vendor đang gián đoạn, cần phân biệt lỗi hạ tầng tạm với cấu trúc không thể tái lập.
Dù nguyên nhân nào, app vẫn cần kế hoạch phát hành khi sự cố xảy ra vào ngày hotfix.
## 8. Phương pháp đọc mã native có trọng tâm

### 8.1. Review theo đường đi của một thao tác

Không cần đọc repository từ dòng đầu tới dòng cuối để bắt đầu có kết luận.
Chọn một thao tác bắt buộc, ví dụ chụp ảnh và nhập vào phiếu offline, rồi lần theo nó từ API chung xuống platform và quay lại.
Đọc thêm các đường lỗi, hủy và cleanup của cùng thao tác.

```text
API app
  -> validate payload
  -> bridge/module entry point
  -> acquire host / check prerequisites
  -> create native operation
  -> receive native callback
  -> normalize result or error
  -> transfer file ownership
  -> complete request / emit event
  -> release listeners, handles and temporary resources
```

Ở mỗi mũi tên, hỏi dữ liệu thuộc ai, luồng nào thực thi, trạng thái nào có thể thay đổi và ai kết thúc công việc.
Một hàm chính rất ngắn vẫn có thể gọi một singleton giữ Activity suốt process.
Một bridge typed vẫn có thể gọi SDK không hỗ trợ hủy.

### 8.2. Danh sách tệp đầu vào hợp lý

Một lượt review thường bắt đầu ở:

- Public API và model mà app nhận.
- Entry point native và code đăng ký module/plugin.
- Implementation của thao tác cốt lõi.
- Listener/delegate, cancellation và dispose/detach.
- Build manifest, dependency declaration và packaging.
- Test liên quan cùng regression fixture.
- Changelog, migration guide và issue giải thích những đoạn workaround.

Đây là phạm vi review ban đầu, không phải bảo đảm mọi lỗi nằm ở đó.
Nếu thao tác chuyển qua vendor binary hoặc một thread manager dùng chung, cần theo cạnh đó hoặc ghi giới hạn không thể xem.
Tránh kết luận “native source sạch” sau khi chỉ đọc file public wrapper.

### 8.3. Dùng một checklist câu hỏi thay vì đánh giá phong cách

Không đồng nhất chất lượng với sở thích format, tên biến hoặc độ dài class.
Những điều đáng ưu tiên là hành vi quan sát được và khả năng sửa:

| Trục | Câu hỏi review |
|---|---|
| Ownership | Ai giữ resource, ai được quyền đóng, ai sở hữu file đầu ra? |
| Lifetime | Callback có thể tồn tại lâu hơn host/runtime/request không? |
| Concurrency | Có shared mutable state, race, reentrancy hoặc deadlock không? |
| Completion | Mỗi request kết thúc một lần, nhiều lần hay không có giới hạn? |
| Cancellation | Hủy có dừng work, chặn callback hay chỉ đổi UI? |
| Error | Phân biệt lỗi người dùng, môi trường, cấu hình và SDK không? |
| Data | Ghi file/DB có nguyên tử và có migration/recovery không? |
| Observability | Có đủ mã lỗi và metadata để chẩn đoán mà không lộ dữ liệu? |
| Build | Artifact có đủ cấu hình, variant và dependency đúng không? |
| Testability | Có thể kích hoạt đường lỗi mà không phụ thuộc thao tác tay ngẫu nhiên? |

Review tốt tạo một finding có điều kiện kích hoạt, tác động và evidence.
“Code hơi rối” không giúp quyết định release; “callback sau detach truy cập Activity cũ” giúp chọn phép kiểm và sửa cụ thể.

### 8.4. Xếp mức finding theo tác động

Một cách phân loại trong nhóm:

1. **Chặn quyết định:** mất dữ liệu, truy cập chéo tài khoản, artifact không thể dùng trên target bắt buộc, lỗi bảo vệ dữ liệu chưa rõ.
2. **Cần sửa trước tích hợp:** callback lặp làm operation trùng, resource không được đóng, lỗi làm luồng cốt lõi treo.
3. **Có thể quản lý với giới hạn:** thiếu một thông báo lỗi, workaround nhỏ có regression test và owner.
4. **Cải tiến:** tài liệu hoặc cấu trúc giúp bảo trì nhưng chưa tác động hành vi yêu cầu.

Mức độ phụ thuộc scope.
Một leak nhỏ trong màn được dùng vài lần có thể khác leak camera session ở app vận hành tám giờ.
Không cần gán mọi finding là “critical” để yêu cầu chú ý; cần mô tả tác động thật.

## 9. Android: ownership, lifecycle và completion

### 9.1. Context và Activity có lifetime khác nhau

Application context phù hợp một số dịch vụ sống theo process; Activity context gắn với giao diện cụ thể.
Một static field giữ Activity có thể giữ toàn bộ view tree sau khi Activity bị thay.
Ngược lại, dùng application context để mở mọi system UI cũng có thể sai vì thao tác yêu cầu host hoặc result registry phù hợp.

Khi xem plugin Android, hỏi:

- Nó cần Activity cho bước nào và giữ reference bao lâu?
- Có xử lý attach/detach và thay Activity do configuration change không?
- Listener được gỡ khỏi host cũ trước khi gắn host mới không?
- Request đang chờ được kết thúc hoặc chuyển giao thế nào?
- Plugin chạy từ service/headless context có trả lỗi rõ khi không có UI host không?

Chỉ kiểm `activity != null` tại đầu request không loại hết race: Activity có thể detach trong lúc native SDK chờ kết quả.
Cần quy định lifetime của operation và cách bỏ callback cũ.

### 9.2. Đoạn mã có vấn đề để luyện review

```kotlin
// Ví dụ cố ý có lỗi; không dùng làm implementation.
object SharedCapture {
    var activity: Activity? = null
    var pending: MethodChannel.Result? = null

    fun capture(result: MethodChannel.Result) {
        pending = result
        VendorCamera.open(activity!!) { file ->
            pending?.success(file.absolutePath)
        }
    }
}
```

Những vấn đề không thể giải quyết chỉ bằng đổi `!!` thành `?.`:

1. Singleton giữ Activity ngoài lifetime của host.
2. Request thứ hai ghi đè result của request thứ nhất.
3. Callback cũ có thể hoàn tất result của request mới.
4. Không có đường lỗi, timeout hoặc hủy.
5. Không reset `pending` sau completion.
6. Không quy định file tạm thuộc ai và tồn tại bao lâu.
7. Không bảo đảm thread trả kết quả đúng contract của bridge đang dùng.
8. Không gắn callback với phiên runtime hoặc tài khoản.

Một package có đoạn tương tự có thể vẫn qua demo một lần chụp thành công.
Thử nghiệm phải tạo hai request liên tiếp, rời màn trong lúc chờ và nhận callback trễ để lộ lỗi.

### 9.3. Single-flight là một chính sách cần công khai

Nếu SDK chỉ cho một camera operation tại một thời điểm, plugin có thể từ chối request thứ hai bằng `BUSY`.
Đây thường dễ hiểu hơn âm thầm ghi đè pending callback.
Nếu muốn queue, phải có thứ tự, giới hạn, hủy từng request và hành vi khi host mất.
Không vô tình tạo queue bằng một list callback không có giới hạn.

Một cấu trúc trung lập:

```kotlin
// Mã minh họa logic sở hữu request, lược bỏ bridge và API SDK thật.
class RequestSlot<T>(
    private val deliver: (T) -> Unit
) {
    private val completed = AtomicBoolean(false)

    fun complete(value: T): Boolean {
        if (!completed.compareAndSet(false, true)) return false
        deliver(value)
        return true
    }
}
```

`AtomicBoolean` chỉ bảo vệ quyết định hoàn tất tối đa một lần.
Nó không tự chọn thread, không hủy SDK, không xóa file và không làm mọi state khác thread-safe.
Review phải xem `deliver` được thực hiện ở đâu và reference slot được gỡ thế nào sau completion.

### 9.4. Generation token chặn callback thuộc host cũ

Một operation có thể giữ ID hoặc generation lúc bắt đầu.
Khi detach hoặc thay runtime, tăng generation và kết thúc các request chịu ảnh hưởng.
Callback đến sau phải được nhận diện là stale trước khi đụng host hoặc consumer mới.

```text
generation 10: request R1 bắt đầu ở host H1
host H1 detach: generation tăng thành 11; R1 nhận Interrupted
host H2 attach: generation 11
callback R1 đến: mang generation 10 -> không cập nhật H2
request R2: generation 11 -> chỉ nhận callback của R2
```

Không dùng generation để bỏ rơi file đã được SDK tạo.
Nhánh callback stale vẫn cần cleanup file tạm hoặc chuyển nó vào cơ chế recovery theo contract.
Một guard bảo vệ UI nhưng để lại hàng trăm file nhạy cảm chưa quản lý vẫn là thiếu ownership.

### 9.5. Coroutines phải có scope đúng

Nếu plugin dùng coroutine, xem scope được tạo và hủy theo engine, host, session hay process.
`GlobalScope` hoặc scope tự tạo không bao giờ cancel dễ làm công việc sống lâu hơn consumer.
Một `Job` hủy ở Dart/JS không tự hủy native coroutine nếu bridge không nối cancellation.

Các câu hỏi:

- Scope có `SupervisorJob` hoặc quan hệ cha con có ý nghĩa không?
- Exception có bị nuốt mà không hoàn tất request không?
- Blocking IO có chạy trên dispatcher phù hợp không?
- Coroutine có giữ Activity qua một suspension point không?
- `finally` có đóng stream/file descriptor và gỡ listener không?
- Nếu SDK không hỗ trợ hủy, plugin định nghĩa bỏ kết quả và cleanup thế nào?

Không chọn dispatcher theo tên cho có vẻ đúng.
Một API SDK có thể yêu cầu main thread để gọi và trả callback trên executor riêng; cần đọc contract của đúng SDK.
Phân biệt thread dùng gọi API, thread SDK dùng làm việc và thread gửi kết quả qua bridge.

### 9.6. Listener và resource phải được tháo ở mọi đường kết thúc

Tìm cặp đăng ký/hủy đăng ký và acquire/release:

| Đăng ký hoặc mở | Kết thúc tương ứng cần tìm |
|---|---|
| Activity result listener | Gỡ khi host/plugin detach |
| Broadcast receiver | Unregister theo lifetime đã chọn |
| Sensor/camera callback | Stop/unregister/close theo API |
| Cursor hoặc stream | `use`/`finally` hoặc ownership chuyển rõ |
| Executor/thread | Shutdown nếu thuộc plugin và không dùng chung |
| File tạm | Import, xóa hoặc ghi vào recovery registry |
| Coroutine scope | Cancel khi owner kết thúc |

Không yêu cầu đóng resource do bên khác sở hữu.
Ví dụ một executor dùng chung được app truyền vào không nên bị plugin tự shutdown khi một màn đóng, trừ khi contract nói plugin nhận ownership.
Review cả **thiếu đóng** và **đóng nhầm**.

### 9.7. Manifest merge là một phần của review native

Plugin có thể thêm permission, provider, service, receiver hoặc metadata qua manifest của thư viện.
App cần xem manifest cuối cùng của build candidate.
Không đánh giá chỉ bằng manifest app trước merge.

Finding có thể là provider bị export không cần thiết, service chạy ngoài scope, quyền thêm vào không được brief yêu cầu hoặc authority xung đột giữa flavor.
Cách xử lý phụ thuộc API/OS và mục đích thực, không sao chép một đoạn manifest override từ issue khác mà không hiểu.
Ghi cả điều plugin yêu cầu và điều app thực nhận sau merge.

### 9.8. Lỗi release chỉ xuất hiện ở resource hoặc reflection

Review mã native khi dùng class name dạng chuỗi, serialization reflection, JNI lookup hoặc resource lookup theo tên.
Những đường đó có thể cần packaging/consumer rules cụ thể.
Một test mock không chạy đường load thật sẽ không phát hiện thiếu class trong release.

Nếu một workaround giữ toàn bộ package SDK được thêm vào app, coi đó là dependency của integration và ghi owner.
Khi upstream sửa, kiểm có thể bỏ workaround hay chưa.
Workaround không được để thành một dòng cấu hình vô chủ tồn tại qua nhiều năm nâng cấp.

## 10. iOS: ARC, delegate, queue và app host

### 10.1. Ownership của closure và delegate cần được đọc trực tiếp

Swift/Objective-C dùng ARC cho phần lớn object; ARC không tự loại retain cycle.
Một object giữ completion closure, closure giữ object và object chỉ bỏ closure khi completion xảy ra có thể tạo vòng giữ nếu SDK không bao giờ trả kết quả.
Delegate là `weak` hay `strong` cũng ảnh hưởng lifecycle thực.

Khi review, vẽ những cạnh reference quan trọng:

```text
Plugin -> coordinator -> SDK session
SDK session -> completion closure -> coordinator
Coordinator -> pending callback -> bridge/runtime context
Coordinator -> presenting controller (weak hay strong?)
```

Không mặc định thêm `[weak self]` ở mọi nơi là đủ.
Nếu `self` biến mất rồi callback không được hoàn tất, consumer có thể chờ mãi.
Cần owner rõ cho operation và nhánh kết thúc khi owner bị giải phóng.

### 10.2. Ví dụ một vòng giữ dễ bị bỏ sót

```swift
// Ví dụ cố ý có rủi ro; SDK giả định.
final class CaptureCoordinator {
    var completion: ((String) -> Void)?
    var session: VendorSession?

    func start() {
        session = VendorSession()
        session?.onFinish = { path in
            self.completion?(path)
            self.session = nil
        }
    }
}
```

Nếu `VendorSession` giữ `onFinish`, coordinator giữ session và closure giữ coordinator, đường `onFinish` không xảy ra có thể giữ cả chuỗi.
Ngoài ra không có đường hủy/lỗi và completion không được reset.
Bản sửa phải dựa contract SDK: ai giữ session cho đến khi kết thúc, hủy có gọi callback không và callback có thể đến sau hủy không.
Một thay đổi capture list chưa trả lời những câu hỏi đó.

### 10.3. Cô lập state vào một queue hoặc actor

Completion có thể đến từ queue nền trong khi UI gọi cancel trên main queue.
Nếu cả hai thay `pending` và xóa file mà không đồng bộ, app có thể hoàn tất hai lần hoặc xóa file vừa trao cho consumer.
Một giải pháp là đưa state machine vào một serial queue hoặc actor; UI presentation vẫn tuân thủ yêu cầu main thread của API.

Ví dụ khái niệm với `@MainActor`:

```swift
// Skeleton minh họa state; cần ghép với bridge/SDK thật.
@MainActor
final class CaptureState {
    enum Phase {
        case idle
        case running(UUID)
        case finished(UUID)
    }

    private(set) var phase: Phase = .idle

    func begin(id: UUID) -> Bool {
        guard case .idle = phase else { return false }
        phase = .running(id)
        return true
    }

    func finish(id: UUID) -> Bool {
        guard case .running(let current) = phase,
              current == id else { return false }
        phase = .finished(id)
        return true
    }

    func resetAfterDelivery() {
        phase = .idle
    }
}
```

Skeleton không chứng minh callback từ vendor tự chạy trên main actor.
Adapter phải chuyển vào isolation domain đúng cách, giữ operation ID và quy định khi nào reset sau delivery.
Nếu reset quá sớm, callback lặp của request cũ có thể lẫn với request mới nếu thiếu kiểm ID.

### 10.4. View controller là tài nguyên của UI host

Plugin có thể tìm top-most view controller bằng cách duyệt window, nhưng app có nhiều scene hoặc luồng presentation phức tạp.
Cách tìm một global controller có thể không đúng host mà người dùng đang tương tác.
Review việc nhận host/presenter và hành vi khi không có controller sẵn sàng.

Hỏi plugin xử lý gì khi một modal khác đang hiển thị, app inactive, scene bị ngắt hoặc user dismiss bằng gesture.
Một đường `present()` thành công chưa đồng nghĩa completion sẽ tới đúng lúc.
Nếu plugin không quản lý UI, tài liệu phải nói rõ app chịu trách nhiệm cung cấp controller và gọi cleanup.

### 10.5. Continuation và async wrapper cần đúng một lần resume

Bọc callback thành `async` có thể làm public API đẹp hơn nhưng giữ nguyên rủi ro callback lặp hoặc không bao giờ đến.
Một checked continuation phải được resume đúng một lần theo contract; hủy task không tự biết cách cancel SDK.
Review mối nối giữa task cancellation, vendor cancellation và completion.

```text
Task cancel
  -> đánh dấu operation cancelled trong state được cô lập
  -> yêu cầu SDK cancel nếu hỗ trợ
  -> hoàn tất consumer theo contract đúng một lần
  -> xử lý callback vendor đến muộn bằng operation ID
  -> cleanup file hoặc handle mà SDK tạo sau đó
```

Nếu SDK không bảo đảm callback sau cancel, wrapper không được chờ callback đó vô hạn để kết thúc.
Nếu SDK có thể gọi callback sau cancel, wrapper không được dùng continuation đã resume lần nữa.
Lỗi nằm ở hợp đồng trạng thái, không chỉ ở cú pháp async.

### 10.6. NotificationCenter, KVO và token quan sát

Tìm mọi observer và token cancellation tương ứng.
Closure observer có thể giữ coordinator; token bị quên có thể làm callback tới object không còn đúng session.
Combine subscription hoặc task quan sát cũng cần lifetime rõ.

Không dùng `deinit` làm cơ chế cleanup duy nhất nếu một vòng giữ ngăn `deinit` chạy.
Cần một phương thức kết thúc idempotent do owner gọi ở thời điểm xác định.
`deinit` có thể là lớp bảo vệ cuối và nơi kiểm invariant, tùy resource và thread contract.

### 10.7. Binary framework và sự phụ thuộc Swift

Plugin có source Swift không có nghĩa mọi mã native đều đọc được; source đó có thể chỉ gọi framework đóng.
Review manifest và binary framework cùng nhau.
Các vấn đề cần hỏi gồm deployment floor, variant device/simulator, cách link, resource bundle, module interface và hỗ trợ toolchain được vendor công bố.

Không đưa ra quy tắc “mọi Swift binary đều dùng được với mọi compiler” hoặc “phải build lại tất cả” nếu chưa biết cấu hình phân phối.
Dùng tài liệu vendor và phép build/link thật cho target đã chọn.
Khi vendor nói hỗ trợ một dải Xcode, ghi đúng dải trong hồ sơ thay vì ghi “iOS supported”.

### 10.8. Privacy manifest là evidence bổ sung

Một privacy manifest giúp mô tả hành vi của SDK trong định dạng platform hỗ trợ.
Nó không tự chứng minh SDK chỉ làm những gì đã khai, không thay app privacy inventory và không thay review đường dữ liệu.
Kiểm manifest có nằm trong artifact được phân phối và có khớp version SDK thực dùng hay không.

Nếu một plugin tái đóng gói SDK nằm trong phạm vi yêu cầu của Apple, không giả wrapper làm mất nghĩa vụ của SDK đó.
Kiểm quy định hiện hành ở thời điểm nộp app và nguồn chính thức; bài không cố định danh sách SDK hay deadline như một hằng số lâu dài.
[Apple — Third-party SDK requirements](https://developer.apple.com/support/third-party-SDK-requirements/)

## 11. Boundary contract: nhận diện chất lượng từ API chung

### 11.1. API tốt không che semantics quan trọng

Một plugin có thể chuẩn hóa dữ liệu để app dễ dùng mà vẫn giữ khác biệt có ý nghĩa.
Nếu Android trả URI cần quyền tạm còn iOS trả file URL trong vùng sandbox, public API nên giải thích cách đọc và lifetime.
Đổi cả hai thành chuỗi không làm semantics trở nên giống nhau.

Một model tốt hơn cho chứng từ:

```typescript
// Contract giáo dục, không phải API của package thương mại.
type CaptureOutcome =
  | { kind: 'captured'; temporaryHandle: string; mimeType: string }
  | { kind: 'cancelled'; reason: 'user' | 'host_lost' | 'request_cancelled' }
  | { kind: 'failed'; code: string; diagnosticRef?: string };

interface AttachmentCapture {
  capture(requestId: string): Promise<CaptureOutcome>;
  cancel(requestId: string): Promise<void>;
  dispose(): Promise<void>;
}
```

`temporaryHandle` cố ý chưa là attachment bền vững.
App phải nhập file thành tài nguyên của phiếu trước khi báo lưu thành công.
Nếu plugin nhận luôn trách nhiệm nhập file, contract phải ghi atomicity, account ownership và recovery của bước đó.

### 11.2. Error contract cần ổn định và đủ thông tin

Một `Exception("Something went wrong")` làm app khó chọn retry, giải thích hay báo cấu hình sai.
Một raw native exception nguyên văn có thể thay theo OS, locale và chứa đường dẫn hoặc dữ liệu nhạy cảm.
Review cách chuẩn hóa mã lỗi và metadata.

| Lỗi chuẩn hóa | Hành vi app có thể chọn |
|---|---|
| `USER_CANCELLED` | Kết thúc êm, không hiện báo động lỗi kỹ thuật |
| `HOST_UNAVAILABLE` | Chờ UI hợp lệ hoặc yêu cầu thử lại |
| `BUSY` | Giữ một request hoặc hướng dẫn đợi |
| `PERMISSION_REQUIRED` | Chuyển vào flow quyền của app |
| `STORAGE_UNAVAILABLE` | Bảo toàn trạng thái và hướng dẫn dung lượng/quyền phù hợp |
| `SDK_UNAVAILABLE` | Tắt feature bị ảnh hưởng và ghi diagnostic |
| `INTERRUPTED` | Khôi phục hoặc cho người dùng bắt đầu lại an toàn |
| `INTERNAL_FAILURE` | Ghi metadata đã lọc và cung cấp mã hỗ trợ |

Không tự gán mọi lỗi là retryable.
Lặp lại camera request sau user cancel có thể vi phạm ý định người dùng; lặp ghi file bằng tên mới có thể tạo bản sao không quản lý.
Retry phải bám operation identity và state.

### 11.3. Schema typed không thay validation

Codegen phát hiện một số mismatch kiểu và tên method, nhưng input vẫn có thể sai miền giá trị, quá lớn hoặc không phù hợp trạng thái.
Native side phải kiểm các ràng buộc mà nó chịu trách nhiệm.
Ví dụ quality từ 0 đến 100, kích thước đầu ra giới hạn, handle thuộc phiên hiện tại và request ID chưa bị dùng sai.

Nếu native module được dùng từ nhiều consumer, không đặt mọi kiểm tra trong một màn UI.
Cũng không gửi cùng một dữ liệu nhạy cảm qua nhiều lớp chỉ vì DTO có trường đó.
Boundary nhỏ làm review và thay thế dễ hơn.

### 11.4. Event stream cần semantics về thứ tự và mất sự kiện

Plugin stream sensor hoặc SDK event cần nêu:

1. Listener đăng ký trước hay sau khi bắt đầu operation?
2. Có phát lại trạng thái hiện tại khi subscribe không?
3. Event có thể duplicate, reorder hoặc bị coalesce không?
4. Khi consumer chậm, buffer có giới hạn gì?
5. Unsubscribe có dừng native work không?
6. Runtime reload có giữ native session hay tạo session mới?

Không áp cùng chính sách cho mọi event.
Có thể coalesce mức zoom hoặc progress; không tùy tiện bỏ sự kiện xác nhận thanh toán hay đã lưu chứng từ.
Học viên cần đối chiếu policy với invariant nghiệp vụ trước khi đánh giá “stream hiệu quả”.

### 11.5. Khả năng thay thế nên được kiểm từ consumer

Nếu domain import trực tiếp enum của plugin, mọi migration sẽ lan tới use case, test và UI.
Adapter nội bộ có thể dịch sang model ứng dụng và giới hạn ảnh hưởng.
Nhưng adapter không nên bọc toàn bộ SDK nếu app chỉ cần ba thao tác.

```text
UI/use case
  -> AttachmentCapturePort
  -> FieldCaptureAdapter
  -> plugin API
  -> Android/iOS implementation

Domain giữ:
  AttachmentId, CaptureOutcome, AttachmentMetadata
Domain không giữ:
  VendorSession, CBPeripheral, Activity, UIViewController
```

Adapter cũng không phải nơi che lỗi mà không hiểu.
Nếu plugin không có cancellation, adapter cần công bố giới hạn và xử lý callback trễ; thêm một method tên `cancel` không tạo ra native cancellation thật.
Đây là tiêu chí đánh giá lối thoát có thực hay chỉ đổi tên phụ thuộc.
## 12. Dữ liệu offline, file và sự gián đoạn

### 12.1. Plugin nhận ảnh không đồng nghĩa app đã có attachment

Giả sử camera SDK trả một đường dẫn tới cache.
Nếu app ghi đường dẫn đó vào phiếu rồi đánh dấu “đã lưu”, lần hệ thống dọn cache tiếp theo có thể khiến chứng từ mất.
Chất lượng integration phụ thuộc việc chuyển file từ vùng tạm sang tài nguyên mà app sở hữu và quản lý.

Một contract rõ có thể phân biệt:

```text
CAPTURED_TEMPORARY
  -> IMPORTING
  -> ATTACHMENT_COMMITTED
  -> SYNC_PENDING
  -> SERVER_CONFIRMED

Failure before ATTACHMENT_COMMITTED:
  Phiếu không được báo có attachment hoàn chỉnh.
Failure after ATTACHMENT_COMMITTED:
  File và metadata được khôi phục từ storage của app.
```

Không yêu cầu mọi plugin camera tự triển khai toàn bộ state machine nghiệp vụ.
Cần biết trách nhiệm nằm ở plugin, adapter hay repository của app và có bằng chứng tại đúng boundary đó.
Nếu không bên nào nhận ownership, một happy path rất dễ che lỗ hổng.

### 12.2. Atomicity giữa file và metadata

File system và database thường không chia sẻ một transaction đơn giản.
Nếu process chết sau khi copy file nhưng trước khi ghi metadata, có thể còn orphan file.
Nếu metadata commit trước khi file hoàn tất, có thể có attachment trỏ file thiếu.

Một cách thiết kế cho tình huống giáo dục:

1. Tạo `attachmentId` bền vững và bản ghi import đang chờ.
2. Copy hoặc ghi file vào tên staging trong vùng app quản lý.
3. Kiểm kích thước, loại dữ liệu và checksum theo nhu cầu.
4. Chuyển file tới tên cuối theo cơ chế phù hợp file system.
5. Commit metadata “local ready” trong database.
6. Recovery quét những import chưa hoàn tất và phân loại tiếp tục/xóa.

Đây là trình tự minh họa cần điều chỉnh theo storage API, sandbox, threat model và yêu cầu durability thực.
Không gán một thao tác rename là bảo đảm chống mọi mất điện trên mọi file system.
Điểm review là có phân tích crash windows và recovery thay vì ngầm coi hai bước là nguyên tử.

### 12.3. Kiểm account ownership khi callback đến muộn

Nhân viên A mở camera rồi đăng xuất; B đăng nhập trước khi SDK trả kết quả.
Nếu callback đọc “tài khoản hiện tại” để gắn ảnh, dữ liệu của A có thể vào phiếu của B.
Một check lúc bắt đầu chưa đủ nếu operation sống qua thay đổi session.

Operation nên giữ owner identity phù hợp và một session generation.
Khi hoàn tất, app kiểm owner còn hợp lệ hoặc chuyển kết quả vào trạng thái cách ly/recovery theo chính sách.
Không tự gắn dữ liệu nhạy cảm vào account mới để tránh mất file.
Cũng không xóa toàn bộ ảnh đã commit của A chỉ vì A logout nếu chính sách lưu offline yêu cầu khác.

```text
R17 bắt đầu: owner=A, sessionGeneration=6, receipt=P91
Logout: generation=7; dừng/đánh dấu interrupted R17
B login: owner=B, generation=8
Callback R17: không được gắn vào owner=B hoặc phiếu mới
File tạm R17: cleanup hoặc recovery theo policy đã định
```

Review phải xem identity đi qua bridge và callback bằng gì.
Một singleton native giữ `currentAccount` mutable có thể tạo cùng lỗi dù domain code không đổi account.

### 12.4. Migration dữ liệu là tiêu chí plugin storage

Với database, secure storage hoặc cache có dữ liệu quan trọng, hỏi:

- Version mới đọc file cũ thế nào?
- Migration có transaction hoặc checkpoint không?
- Khi thiếu dung lượng, app giữ bản cũ hay làm hỏng cả hai?
- Nếu app bị kill giữa migration, lần mở sau làm gì?
- Có cần export/import khi chuyển implementation không?
- Key, encoding, timestamp và schema metadata có thay đổi không?
- Có đường đọc an toàn khi một thiết bị chưa nâng app nhưng dữ liệu đồng bộ đã đổi?

Không dùng nút “clear app data” làm kế hoạch migration production cho dữ liệu chưa đồng bộ.
Nếu thư viện chỉ là cache có thể tái tạo, xóa cache có thể hợp lý, nhưng phải xác nhận dữ liệu trong đó thực sự tái tạo được.
Tên folder `cache` không chứng minh mọi nội dung đều có thể bỏ.

### 12.5. Hủy tác vụ không tự đồng nghĩa rollback dữ liệu

Một request cancel có thể tới sau khi native SDK đã ghi file hoặc backend đã nhận upload.
Contract cần phân biệt hủy ý định của consumer với việc đảo ngược side effect.
Với upload, plugin có thể báo interrupted nhưng server đã commit; app phải reconcile bằng operation ID phù hợp.

Từ góc nhìn đánh giá plugin, tìm tài liệu về thời điểm side effect và semantics của cancel.
Nếu SDK không cung cấp idempotency hoặc trạng thái operation, app có thể cần lớp repository riêng để bảo vệ nghiệp vụ.
Không chọn một wrapper chỉ vì có `cancel()` mà không kiểm nó thực sự gọi gì và giữ invariant nào.

### 12.6. Bộ crash windows để review bằng bàn

| Điểm gián đoạn | Điều cần khôi phục hoặc dọn |
|---|---|
| Trước native request | Không còn request pending vô hạn |
| SDK đã chụp, chưa trả callback | Có hoặc không có recovery handle; giới hạn phải rõ |
| Callback trả file tạm, chưa import | Dọn file tạm hoặc tiếp tục import có registry |
| Copy file staging chưa xong | Không công bố attachment hoàn chỉnh |
| File cuối đã có, metadata chưa commit | Phát hiện orphan qua import record |
| Metadata commit, UI chưa nhận kết quả | Mở lại đọc attachment đã có; không chụp lại để tạo bản sao |
| Upload commit, ACK mất | Reconcile cùng operation identity |
| App nâng version trước recovery | Recovery hiểu schema cũ hoặc migration rõ |

Đây là phương pháp phân tích, không phải tuyên bố mọi SDK đều hỗ trợ phục hồi toàn bộ.
Một giới hạn không thể phục hồi trước callback có thể chấp nhận nếu product không báo ảnh đã lưu và cho người dùng chụp lại.
Một ảnh đã được xác nhận local commit mà vẫn biến mất là mức tác động khác.

## 13. Kiểm đường dữ liệu, nguồn gốc và quyền sử dụng

### 13.1. Bắt đầu bằng dữ liệu plugin có thể thấy

Camera SDK thấy ảnh; crash SDK có thể thấy stack và metadata; authentication SDK có thể thấy token hoặc định danh; keyboard hoặc document SDK có thể thấy nội dung người dùng nhập.
Không chỉ kiểm endpoint mạng.
Dữ liệu có thể được ghi log, lưu cache, đưa vào filename hoặc gắn vào error description rồi đi qua hệ thống khác.

Lập inventory ngắn:

| Dữ liệu | Nơi phát sinh | Nơi lưu/chuyển | Câu hỏi cần trả lời |
|---|---|---|---|
| Ảnh chứng từ | Camera SDK | Cache, app storage, upload | Có vendor copy ngoài luồng không? |
| Đường dẫn file | Native callback | Log/bridge/domain | Có chứa tên người hoặc đường dẫn riêng tư? |
| Token | Auth adapter | Key store, memory, SDK | SDK nào được tiếp cận và trong bao lâu? |
| Device metadata | SDK diagnostics | Telemetry endpoint | Có cần thiết và có cấu hình tắt không? |
| Database offline | Storage plugin | File mã hóa hoặc không | Ai quản lý key và migration? |

Một network capture không thấy traffic trong một run không chứng minh SDK không bao giờ gửi dữ liệu.
Có thể endpoint chỉ dùng khi crash, khi đồng ý analytics hoặc theo lịch trì hoãn.
Kết hợp tài liệu, cấu hình, source nếu có và thử nghiệm phù hợp.

### 13.2. Quyền và cấu hình được thêm gián tiếp

Plugin có thể yêu cầu thêm permission để hỗ trợ chức năng mà app không dùng.
Native SDK có thể tự khởi tạo qua provider hoặc load hook trước khi app bật feature.
Cần biết việc khai báo và việc chạy thực tế xuất phát từ đâu.

Review không nên dừng ở nút xin quyền.
Hãy xem manifest merge, resource privacy, entitlements, app initialization, default configuration và những endpoint được SDK tài liệu hóa.
Nếu có cách tắt telemetry, xác nhận cấu hình được đặt trước thời điểm SDK khởi tạo và được kiểm trong artifact release.

### 13.3. License của wrapper và SDK có thể khác nhau

Một wrapper có license mở không tự cấp quyền dùng binary vendor phía dưới.
Một package có thể kèm code của bên thứ ba với yêu cầu attribution riêng.
Một dịch vụ SDK có thể yêu cầu tài khoản, hợp đồng hoặc phí theo thiết bị.

Bài học không diễn giải nghĩa vụ pháp lý của từng license.
Hồ sơ kỹ thuật cần ghi tên, nguồn và phạm vi thành phần để quy trình cấp phép của tổ chức đánh giá đúng.
Nếu không có license rõ, đừng tự gán “free vì public repository”.
Nếu muốn fork, kiểm quyền sửa và phân phối tất cả thành phần liên quan, kể cả binary và resource được đóng gói.

### 13.4. Nguồn gốc package là một phần của quyết định

Tên gần giống package phổ biến, repository mới chuyển chủ hoặc script cài đặt thêm bước tải ngoài đều cần điều tra.
Những tín hiệu đó không tự chứng minh hành vi xấu.
Chúng tạo câu hỏi về nguồn và thay đổi quyền mà nhóm cần trả lời trước khi nhận mã vào build.

Các kiểm tra có mục đích:

1. Đối chiếu registry với repository/documentation chính thức.
2. Ghi người hoặc tổ chức phát hành theo evidence công khai phù hợp.
3. Xem thay đổi source, manifest, script và artifact giữa version đang dùng và đề xuất.
4. Kiểm native binary mới xuất hiện có nguồn nào.
5. Kiểm quy trình pin/lock/verify có bao phủ artifact đó không.
6. Tách bước resolve/build khỏi credentials có quyền rộng không cần thiết.

Không in token registry, signing credential hoặc biến môi trường bí mật vào report.
Log build cần đủ cho truy vết nhưng được lọc các trường nhạy cảm.
Một dependency review không nên tạo thêm nơi lộ secret.

### 13.5. Advisory cần kết luận theo graph và phạm vi dùng

Nếu có báo cáo lỗ hổng, xác định version bị ảnh hưởng, thành phần thực có trong artifact và đường code app dùng.
Sau đó chọn update, mitigation hoặc tắt phạm vi phù hợp theo mức tác động.
Không dismiss chỉ vì “app không gọi method đó” nếu vulnerable component có thể được kích hoạt gián tiếp.

Ngược lại, không tuyên bố cả sản phẩm bị khai thác chỉ vì scanner báo tên thư viện cùng họ.
Cần đối chiếu artifact và điều kiện ảnh hưởng.
Hồ sơ nên giữ cả kết luận và evidence để người sau không phải đoán tại sao một cảnh báo được xử lý hoặc chấp nhận có điều kiện.

## 14. Thiết kế PoC để kiểm chất lượng implementation

### 14.1. PoC phải có câu hỏi và oracle

“Đã mở được camera” là một kết quả, chưa phải câu trả lời cho ownership, cancellation và maintenance risk.
Một PoC hữu ích chọn một số rủi ro ưu tiên và nêu trước điều gì sẽ được coi là đạt.
Giới hạn thời gian nhằm giữ phạm vi, không biến hết giờ thành mặc định PASS.

Ví dụ cho `field_capture`:

```text
Question Q1:
  Rời màn trước callback có để request treo và giữ host cũ không?
Oracle:
  Consumer nhận Interrupted/Cancelled đúng một lần theo contract;
  listener và host reference được gỡ;
  callback trễ không cập nhật request mới;
  file tạm được quản lý theo policy.
Evidence:
  Event sequence có request ID, source review, resource observation.
```

Nếu SDK đóng không cho đo reference trực tiếp, dùng evidence gián tiếp phù hợp và ghi giới hạn.
Đừng ghi đã chứng minh “không leak trong mọi trường hợp” từ 10 vòng thao tác.

### 14.2. App host nhỏ giảm nhiễu nhưng không thay app thật

App host nhỏ giúp tập trung lỗi plugin, giảm ảnh hưởng state management và UI phức tạp.
Nó nên cài từ artifact phân phối thật và giữ cấu hình tương đương phần cần kiểm.
Sau đó cần một integration smoke trong app thật để xác nhận host/lifecycle/manifest không khác.

Không dùng app host bỏ mọi dependency khác rồi bỏ qua xung đột khi ghép vào sản phẩm.
Đồ thị cuối và cấu hình cuối vẫn là đối tượng phát hành.
PoC có hai mức evidence: riêng plugin và ghép vào consumer.

### 14.3. Chọn perturbation thay vì lặp happy path

Perturbation là một thay đổi có chủ ý để xem state machine giữ contract không.
Với camera, chọn hủy, đổi host, callback lỗi, storage đầy hoặc request thứ hai.
Với database, chọn migration interrupted và đọc file cũ.
Với event module, chọn unsubscribe, reload runtime và callback đến muộn.

| Rủi ro | Tác động có chủ ý | Điều cần quan sát |
|---|---|---|
| Callback lặp | Fake SDK trả success hai lần | Một completion, không tạo hai attachment |
| Callback trễ | Cancel rồi trả success | Không gắn vào request/account mới |
| Host thay | Detach/attach khi pending | Reference cũ được gỡ, kết quả nhất quán |
| Không có callback | SDK im lặng | Timeout hoặc kết thúc được định nghĩa |
| Lỗi file | Copy/rename thất bại | Không báo local commit sai |
| Build dependency đổi | Resolve với lockfile và nguồn đã ghi | Graph khớp hoặc fail rõ |

Fake SDK giúp tạo race deterministic, nhưng nó không xác nhận vendor thực có semantics đó.
Kết hợp test adapter với vài phép thử SDK thật trong phạm vi thiết bị và build đã chọn.

### 14.4. Phân lớp kiểm thử để biết lỗi ở đâu

Một bộ kiểm hợp lý gồm:

1. **Contract test:** adapter xử lý success/error/cancel theo model của app.
2. **Native unit test:** state machine, request slot, error mapping và file helper.
3. **Native integration:** SDK thật, host thật và resource thật.
4. **Bridge integration:** serialization, codegen, event subscription và runtime lifetime.
5. **Consumer smoke:** luồng tối thiểu trong app release, dữ liệu và config thực.
6. **Upgrade regression:** fixture cũ, native graph mới, app resume và migration.

Không cần viết test cho mọi getter chỉ để tăng coverage.
Ưu tiên những tình huống có thể làm mất dữ liệu, giữ resource, hoàn tất lặp hoặc không thể sửa từ common code.
Coverage dòng là một tín hiệu về vùng chưa chạy, không tự là thước đo chất lượng native.

### 14.5. Oracle cho cancellation cần thỏa thuận trước

Có ít nhất ba contract khả dĩ:

| Contract | Consumer nhìn thấy | Native work |
|---|---|---|
| Cancel mạnh nếu API hỗ trợ | Kết thúc cancelled, không side effect sau điểm bảo đảm | SDK xác nhận dừng |
| Cancel best-effort | Kết thúc cancelled; side effect có thể đã xảy ra | Adapter phải cleanup/reconcile |
| Detach consumer | Consumer ngừng nhận event | Operation có owner khác tiếp tục |

Không gọi mọi contract là lỗi.
Điều quan trọng là phù hợp brief và được triển khai nhất quán.
Một plugin upload nền có thể cần tiếp tục khi màn đóng; một camera modal có thể phải dừng.
Sự khác nhau phải nằm trong API/tài liệu, không phụ thuộc may rủi vào thời điểm callback.

### 14.6. Bằng chứng không chỉ là ảnh chụp màn hình

Lưu event sequence đã lọc dữ liệu:

```text
00.000 request R31 started; owner=A; generation=4
00.120 native session opened; platform=iOS
00.800 consumer cancelled R31
00.805 R31 completed CANCELLED; completionCount=1
00.810 native cancel invoked
01.050 late SDK success for R31 received
01.052 late result ignored for delivery; temporary file scheduled for cleanup
01.100 cleanup completed; activeRequestCount=0
```

Sequence giả định trên cho thấy các điểm cần quan sát, không phải log của một SDK đã chạy.
Log thực nên dùng opaque identifiers và tránh payload, token, đường dẫn nhạy cảm.
Nếu timestamp dùng từ nhiều clock khác nhau, cần chuẩn hóa hoặc ghi nguồn để không suy thứ tự sai.

### 14.7. Dừng PoC với quyết định cụ thể

Một kết quả tốt có thể là:

- **ACCEPT:** qua gate trong scope đã định; có owner và evidence cần thiết.
- **ACCEPT_WITH_CONDITIONS:** phần chưa đạt không thuộc hard gate, có mitigation rõ và thời hạn.
- **HOLD:** thiếu evidence hoặc đang chờ bản sửa trong artifact.
- **REJECT_FOR_SCOPE:** không đáp ứng requirement của use case này.

Không dùng ACCEPT_WITH_CONDITIONS cho mất dữ liệu cốt lõi rồi hẹn sửa sau.
Điều kiện cần có người nhận, đầu ra và trigger hết hiệu lực.
Nếu rủi ro không thể giảm trong thời hạn, scope hoặc phương án kiến trúc phải đổi.

## 15. Scorecard và cách dùng điểm đúng giới hạn

### 15.1. Gate trước, điểm sau

Scorecard giúp so sánh có hệ thống, nhưng không thay phán đoán và evidence.
Hai candidate cùng điểm có thể có loại rủi ro hoàn toàn khác nhau.
Một bên cần thêm docs, bên kia có lỗi mất file; tổng số không được làm chúng trông tương đương.

Quy trình:

```mermaid
flowchart TD
    A["Brief và target scope"] --> B["Sàng lọc nguồn, quyền dùng, target"]
    B --> C{"Hard gates có evidence đạt?"}
    C -->|"Chưa biết"| H["HOLD và phép kiểm cần thêm"]
    C -->|"Không đạt"| R["Loại trong scope hoặc đổi phương án"]
    C -->|"Đạt"| S["Chấm các ưu tiên có trọng số"]
    S --> D["So chi phí sở hữu và khả năng thay thế"]
    D --> E["Quyết định, owner, revisit trigger"]
```

Gate nên ít và có lý do rõ.
Nếu mọi sở thích đều là gate, danh sách không giúp ưu tiên.
Nếu điều bảo vệ dữ liệu chỉ là ưu tiên, scorecard có thể dẫn tới quyết định sai.

### 15.2. Thang mức độ có evidence

Ví dụ thang 0–4 do nhóm tự định cho bài tập:

| Điểm | Mô tả |
|---|---|
| 0 | Không đáp ứng tiêu chí đã xác định |
| 1 | Chỉ có claim hoặc support rất hạn chế trong scope |
| 2 | Đáp ứng một phần; còn work hoặc giới hạn đáng kể |
| 3 | Đáp ứng scope và có evidence phù hợp |
| 4 | Đáp ứng scope, evidence tốt và có thuận lợi bảo trì rõ |

Điểm phải đi cùng trạng thái evidence.
Một UNKNOWN không nên nhận điểm 3 chỉ vì reviewer có cảm giác package đáng tin.
Nếu nhóm dùng 0 để biểu diễn UNKNOWN cho công thức, phải giữ cột trạng thái riêng để không nhầm chưa biết với đã thất bại.

### 15.3. Nhóm tiêu chí ưu tiên

| Tiêu chí | Trọng số ví dụ | Evidence gợi ý |
|---|---:|---|
| Native correctness trong scope | 25 | Source review + integration cases |
| Bảo trì và khả năng nhận bản sửa | 20 | Lịch sử issue/PR/release có lấy mẫu |
| Tương thích toolchain/artifact | 15 | Build matrix và package consumer |
| Tính rõ của contract/API | 10 | Docs, error/cancel/event semantics |
| Test và khả năng tái hiện | 10 | Native/bridge/consumer evidence |
| Thay thế và migration | 10 | Adapter, data export, migration spike |
| Chi phí vận hành hỗ trợ | 10 | Owner, support scope, effort estimate |
| **Tổng** | **100** | Trọng số là giả định học tập |

Công thức với thang 0–4:

```text
Weighted score = Σ(weight_i × score_i / 4)
Maximum = 100 khi tổng weight_i = 100.
```

Không coi chênh 1 điểm là có ý nghĩa nếu bằng chứng còn thô.
Scorecard tốt làm rõ nơi cần điều tra thêm; nó không tạo độ chính xác vượt dữ liệu đầu vào.

### 15.4. Không nhân confidence để che một hard unknown

Một nhóm có thể báo confidence thấp cho tiêu chí vì chưa xem binary vendor.
Điều đó hữu ích, nhưng phép nhân score với confidence không biến một câu hỏi dữ liệu chưa biết thành đã an toàn.
Nếu nó nằm trong hard gate, giữ HOLD đến khi đủ evidence hoặc chọn phương án khác.

Với ưu tiên không phải gate, có thể báo score range thay vì một số.
Ví dụ chi phí hỗ trợ có thể 2–3 cho tới khi nhận quote.
Phân tích candidate có còn dẫn đầu trong các giá trị hợp lý không giúp tránh quyết định quá nhạy với một giả định.

### 15.5. Sensitivity analysis nhỏ nhưng hữu ích

Giả sử A tốt về API nhưng yếu maintenance, B API kém thuận tiện hơn nhưng có support rõ.
Tăng trọng số maintenance trong giới hạn phù hợp sản phẩm và xem thứ tự đổi không.
Nếu chỉ thay 5 điểm trọng số đã đảo kết quả, cần trình bày quyết định là nhạy, không tuyên bố “A thắng rõ”.

Không điều chỉnh trọng số sau khi nhìn kết quả để hợp thức hóa candidate đã thích.
Ghi trọng số ban đầu, lý do đổi và tác động.
Nếu product chuyển từ prototype sang ứng dụng vận hành dài hạn, đổi trọng số có thể hợp lý vì bối cảnh đã đổi.

### 15.6. Ví dụ kết luận không chỉ có tổng điểm

```text
A đạt 81/100, B đạt 78/100 trong scorecard giả định.
Cả hai đã qua gate về target và artifact.
A có API thuận tiện hơn nhưng chỉ một người phát hành iOS.
B có support trả phí bao phủ wrapper và native SDK, chi phí cao hơn.
Nếu team nhận ownership iOS dự phòng, A có thể phù hợp.
Nếu roadmap không có năng lực native dự phòng, B giảm rủi ro phản ứng.
Quyết định chưa dựa riêng vào chênh 3 điểm.
```

Đây là cách dùng scorecard để hỗ trợ một lựa chọn có trách nhiệm.
Nó cho thấy điều kiện tổ chức có thể quan trọng ngang một khác biệt kỹ thuật nhỏ.
## 16. Chi phí sở hữu và quyết định nhận bảo trì

### 16.1. Miễn phí tải xuống không phải miễn chi phí

Chi phí của một plugin gồm tích hợp ban đầu, kiểm chứng, cập nhật, điều tra sự cố, workaround và migration khi thay thế.
Một wrapper miễn phí nhưng cần sửa native mỗi lần nâng framework có thể tốn hơn dịch vụ có phạm vi hỗ trợ rõ.
Một SDK trả phí cũng có thể không phù hợp nếu vendor chỉ hỗ trợ binary, để wrapper cộng đồng ngoài hợp đồng.

Mô hình đơn giản để lập kế hoạch:

```text
TCO trong horizon đã chọn =
  Integration effort
  + Planned upgrades
  + Routine verification
  + Expected incident effort
  + Support/license cost quy đổi phù hợp
  + Exit/migration reserve
```

Không cộng trực tiếp ngày công và tiền nếu chưa có đơn giá/giả định quy đổi.
Đừng xem expected incident effort là bảo đảm lịch: trung bình 4 ngày không có nghĩa sự cố không thể chiếm cả sprint.
Báo thêm các kịch bản thấp/cơ sở/cao khi uncertainty lớn.

### 16.2. Ước lượng theo công việc có đầu ra

Một estimate tốt nói rõ ngày công dùng cho gì:

| Hạng mục | Đầu ra có thể kiểm |
|---|---|
| Đọc source trọng yếu | Findings và vị trí code/commit |
| Ghép adapter | Contract nội bộ và mapping lỗi |
| Native fix | Patch, test và artifact thử nghiệm |
| Build integration | CI target, resolver/packaging evidence |
| Data migration | Fixture cũ, kết quả đối chiếu và recovery |
| Support handoff | Runbook, chủ sở hữu và cách tái hiện |
| Exit reserve | Spike thay implementation hoặc xuất dữ liệu |

“Native work 10 ngày” không đủ để so hai phương án.
Có thể một phương án gồm cả test Android/iOS, phương án khác chỉ sửa Android; hai con số cùng đơn vị vẫn khác phạm vi.
Chuẩn hóa phạm vi trước khi lấy chênh lệch.

### 16.3. Chọn giữa dùng, đóng góp, fork và tự viết

| Phương án | Điều kiện hợp lý | Trách nhiệm đội nhận |
|---|---|---|
| Dùng release nguyên bản | Qua gate, scope phù hợp, có lối thoát | Theo dõi version, regression và ownership |
| Nâng release mới | Fix đã có artifact, migration có thể kiểm | Đọc diff, kiểm graph và thay đổi dữ liệu |
| Gửi fix upstream | Maintainer tiếp nhận, thời hạn cho phép | Reproducer, patch, test và chờ release |
| Patch tạm có quản lý | Fix nhỏ, phạm vi hẹp, cần đi trước release | Pin patch, test, thời hạn bỏ patch |
| Fork | Có quyền, có năng lực release hai target | Bảo trì, bảo mật, rebase, tài liệu, namespace |
| Mua hỗ trợ | Support contract bao phủ phần cần | Kiểm SLA, dữ liệu, escalation và khả năng tích hợp |
| Tự viết adapter native | Scope hẹp, API ổn, team có năng lực | Toàn bộ lifecycle/build/test của hai implementation |
| Đổi workflow/scope | Requirement hiện không khả thi hoặc không đáng chi phí | Quyết định product và truyền đạt giới hạn |

Fork không phải một bản copy xong là hết.
Bạn nhận vai trò phát hành, theo dõi upstream, tiếp nhận bug và cập nhật toolchain.
Nếu không đủ năng lực đó, fork có thể chỉ chuyển rủi ro từ người ngoài vào một repository ít được chăm hơn.

### 16.4. Một fork có thời hạn cần tiêu chí đóng

Một hồ sơ fork tối thiểu:

```text
Base upstream release/commit:
Reason: lỗi cụ thể và scope cần sửa
Patch set: các commit nhỏ có mô tả
License/redistribution review: trạng thái trong quy trình tổ chức
Internal release source: nơi consumer lấy artifact
Owners: Android, iOS, build/release
Regression evidence: phép kiểm của lỗi và luồng chính
Upstream contribution: link hoặc lý do chưa thể gửi
Rebase cadence: khi có release/advisory/toolchain trigger
Exit criteria: upstream release chứa fix và consumer regression PASS
Expiry review: mốc phải quyết định tiếp tục, hợp nhất hoặc thay thế
```

Đừng thêm nhiều feature ngoài nhu cầu vào fork tạm rồi kỳ vọng rebase dễ.
Mỗi divergence làm tăng khoảng cách với upstream và chi phí xác minh.
Một patch không được dùng nữa cũng cần được gỡ có kiểm chứng, tránh khiến app giữ dependency override vô thời hạn.

### 16.5. Native adapter riêng cần phạm vi thật nhỏ

Nếu app chỉ cần import file qua system UI, tự xây một camera engine có thể không tương xứng.
Nếu app cần vendor-specific workflow mà plugin chung không thể biểu đạt, một adapter native mỏng có thể rõ ownership hơn chuỗi workaround.
Chọn theo phần capability và contract app cần giữ.

Mục tiêu không phải đạt phần trăm shared code cao nhất.
Mục tiêu là code có người hiểu, có thể phát hành và có thể sửa khi OS hoặc SDK thay đổi.
Một thiết kế chia sẻ domain nhưng giữ lifecycle UI native có thể giảm số trạng thái khó review ở boundary.

### 16.6. Lối thoát dữ liệu thường đắt hơn lối thoát API

Thay `capture()` bằng hàm khác có thể đơn giản nếu app đã nhập file về model riêng.
Thay storage SDK có thể cần đọc file cũ, chuyển key, giữ transaction và hỗ trợ upgrade interrupted.
Vì vậy, dependency càng giữ nhiều dữ liệu độc quyền càng cần exit spike sớm.

Lối thoát có thể bao gồm export format được tài liệu hóa, fixture phiên bản cũ và adapter đọc song song trong một giai đoạn.
Không hứa downgrade binary là rollback dữ liệu nếu schema đã biến đổi một chiều.
Kế hoạch rollback phải phân biệt **tắt feature**, **đổi code** và **khôi phục dữ liệu**.

## 17. Nâng cấp và theo dõi sau khi chấp nhận

### 17.1. Chấp nhận là bắt đầu ownership

Dependency đã qua đánh giá vẫn có thể nhận release thay đổi hành vi, mất maintainer hoặc bị advisory.
Cần một lịch hoặc trigger để xem lại, tương xứng với criticality.
Không phải mọi package thuần helper đều cần quy trình giống SDK giữ dữ liệu sức khỏe hay thanh toán.

Phân lớp giả định cho Sổ Hiện Trường:

- **Lõi dữ liệu/xác thực:** review khi có release/advisory và mỗi đợt nâng toolchain đáng kể.
- **Native media/device:** theo dõi thay đổi OS, native SDK và support matrix.
- **UI phụ trợ:** update theo nhịp sản phẩm, kiểm visual/accessibility phù hợp.
- **Development-only:** kiểm quyền thực thi và tác động build, không bỏ qua vì không đóng gói runtime.

Tên nhóm chỉ phục vụ phân công trong tình huống.
Criticality cần xét tác động nếu thành phần thất bại, không chỉ số lần method được gọi.

### 17.2. Dependency update là một diff nhiều lớp

Một pull request nâng version nên nêu:

1. Vì sao nâng: fix, feature, policy, toolchain hay giảm nợ bảo trì.
2. Package và native dependencies thay đổi thực tế.
3. API, quyền, endpoint, dữ liệu hoặc support floor thay đổi.
4. Migration và workaround được thêm/bỏ.
5. Evidence đã chạy ở native, bridge và consumer.
6. Giới hạn còn lại, owner và cách rollout/khôi phục phù hợp.

Không bắt người review tìm tất cả thay đổi native từ một dòng lockfile.
Nếu bot tạo update, người có trách nhiệm vẫn cần phân tích phần relevant trước khi merge.
Một patch version có thể có tác động lớn; một major version có thể ít ảnh hưởng scope app dùng.

### 17.3. So sánh manifest và graph theo candidate

Lưu baseline của resolved graph và config quan trọng để nhìn diff.
Khi nâng plugin, kiểm native SDK nào được thêm, bỏ hoặc đổi version, có repository mới hay script mới không.
Đối với iOS, kiểm privacy/resource bundle và cách link.
Đối với Android, kiểm merged manifest, consumer rules và native ABI theo phạm vi app phân phối.

Diff không cần in hàng nghìn dòng vào PR.
Tóm tắt những thay đổi có ý nghĩa và trỏ tới artifact đầy đủ có quyền truy cập.
Nếu graph đổi ngoài dự kiến vì constraint resolution, điều tra trước khi coi update chỉ là sửa API public.

### 17.4. Rollout theo cohort không thay lỗi đã biết

Rollout nhỏ giúp phát hiện lỗi ngoài matrix và giảm phạm vi ảnh hưởng.
Nó không hợp thức hóa một lỗi mất dữ liệu đã tái hiện trong luồng cốt lõi.
Dùng feature flag khi binary và semantics cho phép tắt riêng feature, nhưng giữ pending data và đường recovery.

Theo dõi theo platform, OS, version plugin/native SDK nếu có và loại thao tác.
Metric tổng toàn app có thể che một lỗi iOS nhỏ về số user nhưng nghiêm trọng với nhóm vận hành cụ thể.
Không thu raw ảnh hay token để có segment tốt hơn; metadata tối thiểu thường đủ cho chẩn đoán ban đầu.

### 17.5. Các tín hiệu vận hành nên có

| Tín hiệu | Ý nghĩa cần xem | Giới hạn |
|---|---|---|
| Request không kết thúc | Timeout hoặc missing completion | Cần phân biệt app bị terminate |
| Completion trùng | State machine/SDK callback | Phải dedupe trước side effect |
| Resource đang mở sau dispose | Thiếu cleanup hoặc owner khác | Xác nhận ownership trước khi gọi leak |
| Import file thất bại | Storage, path lifetime, migration | Không log nội dung ảnh |
| Native error theo OS | Tương thích platform/SDK | Không suy nguyên nhân từ correlation duy nhất |
| Build resolve thất bại | Registry, source, credentials, graph | Phân biệt lỗi transient và cấu trúc |
| Patch nội bộ tăng | Divergence và maintenance burden | Có thể do scope mở rộng, cần đọc bối cảnh |

Không cần đưa mọi metric vào dashboard ngay ngày đầu.
Chọn những invariant và failure mode quan trọng của plugin được dùng.
Một log có request ID và mã lỗi tốt thường hữu ích hơn nhiều event analytics chứa thông tin dư.

### 17.6. Khi nào buộc xem lại quyết định?

Ví dụ trigger rõ:

- Native SDK không còn hỗ trợ toolchain cần cho đợt phát hành tới.
- Maintainer ngừng phát hành và không có cơ chế thay thế trong thời hạn của app.
- Patch nội bộ vượt ngưỡng effort mà nhóm đặt ra.
- Có lỗi dữ liệu hoặc quyền truy cập chưa giảm rủi ro được.
- Vendor đổi điều khoản hoặc thực hành dữ liệu không phù hợp brief.
- Candidate khác có lối migration đã chứng minh và TCO thấp hơn trong horizon.

Trigger không nhất thiết tự động yêu cầu thay plugin.
Nó yêu cầu một người có trách nhiệm xem evidence mới và chọn tiếp tục, giảm scope, mua hỗ trợ hoặc migrate.
Không để quyết định tồn tại chỉ vì “trước đây đã chọn rồi”.

## 18. Runbook cho bốn tình huống thường gặp

### 18.1. Lỗi đã merge upstream nhưng app vẫn gặp

**Triệu chứng:** issue đóng với commit sửa, app nâng package gần nhất nhưng crash còn xảy ra.
Điểm cần xác định là bản sửa có đi tới artifact và đường code consumer không.

1. Ghi app build, package version và native graph đã resolve.
2. Xác định commit sửa, release tag và artifact được cho là chứa sửa lỗi.
3. So source đóng gói hoặc provenance; kiểm override/path dependency/cached binary.
4. Kiểm version implementation theo platform nếu plugin federated.
5. Tái hiện bằng minimal consumer cài từ artifact thật.
6. Nếu fix chưa được release, chọn chờ, patch có quản lý hoặc phương án khác.
7. Chỉ đóng nội bộ khi build consumer đã có evidence lỗi được sửa.

Không sửa cache package thủ công rồi báo đã nâng thành công.
Bản vá phải nằm trong nguồn phụ thuộc mà CI và mọi developer có thể lấy lại.
Nếu không truy được quan hệ source-artifact, giữ kết luận UNKNOWN thay vì đoán.

### 18.2. Chỉ Android hoặc iOS bị treo sau cancel

**Triệu chứng:** shared API trả promise/future pending vô hạn trên một nền tảng.
Điều tra theo completion path thay vì cho rằng runtime chung có lỗi.

1. Gắn request ID vào start, cancel, native callback và delivery.
2. Kiểm thread/queue và owner của pending callback.
3. Đọc SDK cancel contract: có callback, có thể callback trễ, hay im lặng?
4. Kiểm detach/dispose có hoàn tất consumer theo contract không.
5. Dùng fake SDK tạo callback không đến, đến trễ và lặp.
6. Review cleanup resource và file tạm ở các branch đó.
7. Tạo regression test native và bridge ở platform bị ảnh hưởng.

Thêm timeout ở UI có thể giảm chờ nhưng không tự giải phóng native resource.
Nếu timeout được dùng như mitigation tạm, phải có owner xử lý orphan operation và ngăn callback cũ ảnh hưởng request sau.
Không chỉ bọc promise bằng một timer rồi coi nguyên nhân đã được sửa.

### 18.3. Nâng plugin làm CI release không resolve hoặc link

**Triệu chứng:** máy developer build debug được, CI sạch release fail.
Cần phân biệt source dependency, toolchain và artifact variant.

1. Thu log đã lọc credentials, exact versions, target và configuration.
2. So resolved graph trước/sau và nguồn repository/URL tải binary.
3. Kiểm cache máy developer có file mà nguồn chính không còn không.
4. Kiểm native variant/ABI, generated output, consumer rules và link config.
5. Cài artifact thật trong app host với cùng target release.
6. Nếu workaround cần override, ghi tác động lên các plugin khác dùng dependency chung.
7. Chốt pin/lock/verify và regression trước khi đưa lại vào app.

Không đổi hàng loạt version tới khi build pass mà không lưu nguyên nhân.
Một tổ hợp tình cờ build được có thể khó tái tạo và tạo nợ tích hợp cho lần nâng tiếp theo.
Mục tiêu của runbook là tìm cạnh dependency hoặc điều kiện build đã thay đổi.

### 18.4. Maintainer dừng hoạt động đúng lúc cần nâng SDK

**Triệu chứng:** không có release phù hợp toolchain mới, issue không được xử lý trong thời hạn sản phẩm.
Đội cần quyết định ownership, không chỉ gửi thêm bình luận “any update?”.

1. Xác định deadline thật và support gap cụ thể.
2. Kiểm có maintainer mới, fork đáng tin hoặc vendor support bao phủ không.
3. Đánh giá patch tối thiểu bằng native reviewers, không mở rộng tính năng.
4. Ước lượng fork có quản lý so với replacement và adapter riêng.
5. Kiểm quyền sửa/phân phối, provenance và dữ liệu migration.
6. Chọn phương án với owner, budget, release source và exit criteria.
7. Cập nhật ADR và thông tin hỗ trợ cho đội app.

Không giả sự vắng mặt là lỗi đạo đức của maintainer cộng đồng.
Sản phẩm có deadline phải tự bố trí nguồn lực phù hợp với mức hỗ trợ mà dependency thật sự cung cấp.
Nếu không có phương án bảo trì đủ năng lực, giảm scope hoặc thay kiến trúc là lựa chọn cần xem xét.

## 19. Bài tập: tám tình huống độc lập

### 19.1. Quy ước chung cho bài tập

Mỗi tình huống A–H độc lập; không cộng chi phí, số issue hay số operation giữa các tình huống.
Tất cả số liệu là synthetic để học cách đánh giá, không phải đo một ecosystem thực.
Thời gian trong bài tập đã được cho theo cùng quy ước; không tự thêm ngày nghỉ hoặc confidence interval khi đề không cung cấp.
Phần tự đối chiếu nằm sau toàn bộ đề để học viên có thể làm trước.

Đầu ra chung nên phân biệt:

- Dữ kiện đã có.
- Điều có thể tính trực tiếp.
- Điều chưa biết và evidence cần bổ sung.
- Gate và quyết định trong phạm vi đề.
- Chủ sở hữu hoặc bước tiếp theo nếu chưa đủ quyết định.

### 19.2. Tình huống A — Phổ biến nhưng có gate chưa đạt

Hai candidate camera giả định cùng đáp ứng API public mà app cần.
Nhóm dùng thang 0–4 và các trọng số dưới đây:

| Tiêu chí | Trọng số | Candidate A | Candidate B |
|---|---:|---:|---:|
| Native correctness | 25 | 2 | 3 |
| Maintenance | 20 | 4 | 3 |
| Build/artifact | 15 | 3 | 3 |
| Contract/API | 10 | 4 | 3 |
| Testability | 10 | 2 | 4 |
| Exit/migration | 10 | 3 | 3 |
| Operational support | 10 | 3 | 3 |

Gate bắt buộc: sau khi app xác nhận attachment đã commit, file phải còn đọc được sau process restart.
A có một reproducer cho thấy nó trả file cache, app hiện ghi nguyên path và mất file trong bài thử recovery.
B có evidence fixture cho việc nhập file vào vùng app quản lý; không có gate failed trong dữ kiện đề.
A có 25.000 sao giả định, B có 900 sao; không có số liệu khác về phổ biến.

Yêu cầu:

1. Tính weighted score của A và B trên 100.
2. A có thể được chấp nhận vì điểm hoặc sao cao hơn không?
3. Finding nằm hoàn toàn ở plugin hay có thể ở integration contract của app? Nêu cách phân định.
4. Cần đầu ra gì trước khi chuyển A từ HOLD sang ACCEPT?
5. Có đủ dữ kiện tuyên bố B tốt hơn trong mọi sản phẩm không?

### 19.3. Tình huống B — Đọc độ trễ bảo trì

Trong cửa sổ cố định, nhóm lấy sáu bug có reproducer cùng loại mức tác động.
Dữ kiện thời gian là số ngày đã chuẩn hóa:

| Bug | Phản hồi kỹ thuật sau báo cáo | Từ báo cáo đến merge | Từ merge đến release |
|---|---:|---:|---:|
| B1 | 1 | 5 | 2 |
| B2 | 2 | 8 | 4 |
| B3 | 1 | 3 | 1 |
| B4 | 5 | 20 | 10 |
| B5 | 3 | 12 | 3 |
| B6 | 2 | Chưa merge | Chưa release |

B6 đã mở 30 ngày ở cuối cửa sổ.
Mẫu được chọn theo tiêu chí viết trước, không có bot response được tính là phản hồi kỹ thuật.
Nhóm muốn báo “thời gian sửa trung bình sáu bug” bằng cách coi B6 là 0 ngày.

Yêu cầu:

1. Tính median thời gian phản hồi kỹ thuật của sáu bug.
2. Tính thời gian từ báo cáo đến release của năm bug đã release.
3. Tính median và trung bình của năm thời gian đã hoàn tất đó.
4. Vì sao không nên đưa B6=0 vào tính resolution time?
5. Viết kết luận bảo trì hai câu có giới hạn, gồm backlog chưa hoàn tất.

### 19.4. Tình huống C — Fork hay thay thế trong 18 tháng?

Hai phương án có cùng scope đã qua gate dữ liệu và build.
Đơn vị mọi hạng mục dưới đây là **ngày công kỹ thuật**, chưa quy đổi tiền.

| Hạng mục trong 18 tháng | Fork F | Replacement R |
|---|---:|---:|
| Tích hợp ban đầu | 8 | 16 |
| Mỗi đợt nâng có kế hoạch | 3 | 2 |
| Số đợt nâng | 4 | 4 |
| Mỗi sự cố dự kiến | 5 | 3 |
| Số sự cố kỳ vọng | 2 | 1 |
| Kiểm xác minh thường kỳ tổng | 6 | 5 |
| Dự phòng migration/exit | 4 | 2 |

Fork cần thêm 0,5 ngày công cho mỗi lần rebase ngoài kế hoạch.
Kịch bản cơ sở không có rebase ngoài kế hoạch; kịch bản cao có 12 lần.
Không có dữ liệu về giá license, downtime hay biến thiên thời lượng sự cố.

Yêu cầu:

1. Tính TCO ngày công cơ sở của F và R.
2. Tính TCO F ở kịch bản cao.
3. Chênh lệch cơ sở và cao so với R là bao nhiêu?
4. Có thể chỉ dùng số kỳ vọng để cam kết lịch hotfix không?
5. Nêu ít nhất ba điều ngoài công thức cần kiểm trước khi chọn.

### 19.5. Tình huống D — Source đã sửa, artifact chưa sửa

Một plugin federated giả định có app-facing package `4.2.1`, Android implementation `4.3.0` và iOS implementation `4.1.8` trong lockfile của consumer.
PR sửa callback iOS lặp đã merge ở commit `FIX-IOS-X`.
Tag release iOS mới `4.1.9` trỏ commit sau bản sửa, nhưng consumer chưa resolve version đó vì constraint app-facing đang giới hạn implementation iOS dưới `4.1.9`.
Example trong repository dùng path dependency tới source local nên không bị giới hạn này.

Yêu cầu:

1. Vì sao example PASS không chứng minh consumer đã có fix?
2. Cần xem các artifact/version/constraint nào?
3. Có nên chỉnh file trực tiếp trong cache registry của máy developer để hotfix không?
4. Đề xuất cách đưa fix vào nguồn dependency có thể tái lập.
5. Evidence nào cần trước khi đóng bug của app?

### 19.6. Tình huống E — Callback trễ sau đổi tài khoản

Operation `R88` bắt đầu cho account A, receipt `PA17`, generation 10.
A logout khi SDK đang chờ; app tăng generation lên 11.
B login và app tăng generation lên 12, mở receipt `PB20`.
SDK trả thành công cho R88 cùng một file tạm, sau đó vì bug SDK trả lại cùng callback lần nữa.
Native singleton hiện dùng `currentAccount` và `currentReceipt` tại thời điểm callback để lưu.

Yêu cầu:

1. Những dữ liệu nào có nguy cơ bị gắn sai?
2. Cần giữ identity gì từ lúc bắt đầu request?
3. Single-completion guard giải quyết gì và chưa giải quyết gì?
4. Generation check cần đi cùng cleanup file thế nào?
5. Viết event sequence mong đợi mà không giả đã khôi phục ảnh vào tài khoản B.

### 19.7. Tình huống F — Graph đổi ngoài package lockfile

App giữ nguyên package Flutter `field_capture 4.2.1` trong `pubspec.lock`.
Build script Android của plugin khai `capture-core:7.+`; native SDK tải `codec.bin` từ URL có tên `latest` trong một script phụ.
Thứ Hai resolver lấy `capture-core 7.3.0`; thứ Sáu lấy `7.4.0` và URL trả byte khác.
Không có Gradle lock state hoặc verification metadata cho hai artifact đó.

Yêu cầu:

1. Tại sao lockfile lớp package chưa đủ tái lập build?
2. Pin, lock và verify sẽ xử lý từng phần nào?
3. Có thể chỉ thêm checksum byte thứ Sáu và coi nguồn đã đáng tin không?
4. Cần lưu evidence gì để so hai build?
5. Nếu plugin không cho thay URL/version, đội có những lựa chọn nào?

### 19.8. Tình huống G — Cleanup và ownership trong Swift

Coordinator giữ session; session giữ closure `onFinish`; closure giữ coordinator.
Khi user cancel, code chỉ dismiss UI và không gọi SDK cancel hoặc xóa closure.
SDK có tài liệu nói completion **có thể không được gọi** sau user cancel.
App có task chờ checked continuation, chỉ resume trong `onFinish`.

Yêu cầu:

1. Vẽ vòng reference gây rủi ro.
2. Vì sao `[weak self]` riêng lẻ chưa bảo đảm task chờ kết thúc?
3. Thiết kế các bước cancel để completion đúng một lần.
4. Cần xác định queue/isolation nào?
5. Nêu ba test deterministic với fake SDK và một phép kiểm SDK thật.

### 19.9. Tình huống H — Đưa ra quyết định còn unknown

Candidate storage S có source mở và test unit tốt.
Nhóm đã build debug Android, chưa build iOS release, chưa xem migration file cũ và chưa biết quyền phân phối native binary được nhúng.
Ứng dụng có 2.000 phiếu offline giả định chưa đồng bộ ở các thiết bị người dùng; product muốn ra mắt bản nâng trong một tuần.
Không có evidence về khả năng đọc file cũ sau nâng.

Yêu cầu:

1. Gán trạng thái cho ba unknown về iOS release, migration và quyền phân phối.
2. Có nên cho điểm cao unit test bù ba unknown đó không?
3. Đề xuất thứ tự công việc để ra quyết định trong tuần.
4. Nếu không đủ evidence migration, lựa chọn scope nào có thể cân nhắc?
5. Viết memo quyết định 5–7 dòng có owner và điều kiện xem lại.
## 20. Tự đối chiếu tám tình huống

### 20.1. A — B có 77,5 điểm; gate của A vẫn chưa đạt

```text
A = 25×2/4 + 20×4/4 + 15×3/4 + 10×4/4
    + 10×2/4 + 10×3/4 + 10×3/4
  = 12,50 + 20,00 + 11,25 + 10,00 + 5,00 + 7,50 + 7,50
  = 73,75 / 100.

B = 25×3/4 + 20×3/4 + 15×3/4 + 10×3/4
    + 10×4/4 + 10×3/4 + 10×3/4
  = 18,75 + 15,00 + 11,25 + 7,50 + 10,00 + 7,50 + 7,50
  = 77,50 / 100.
```

Trong dữ kiện này B có tổng điểm cao hơn A; A chỉ có số sao cao hơn.
Dù A có tổng điểm cao hơn trong một scorecard khác, nó vẫn không qua gate dữ liệu của consumer hiện tại.
Không dùng 25.000 sao làm evidence cho việc file còn tồn tại sau process restart.

Finding có thể nằm ở contract tích hợp: plugin trả file cache đúng tài liệu nhưng app không import trước khi báo đã commit.
Nếu plugin cam kết file bền vững mà vẫn trả cache, finding thuộc implementation/plugin contract.
Phải đọc tài liệu, source và đường app lưu metadata để phân định, sau đó sửa tại đúng owner.
Trước ACCEPT cần artifact/adapter chứa sửa lỗi, recovery fixture pass trong build consumer và ownership file được ghi rõ.
B phù hợp hơn trong scope đề; không đủ dữ kiện tuyên bố B tốt hơn mọi sản phẩm, thiết bị hay horizon.

### 20.2. B — Median phản hồi là 2 ngày, không gán bug mở bằng 0

```text
Phản hồi kỹ thuật đã sắp xếp: 1, 1, 2, 2, 3, 5.
Median = (2 + 2) / 2 = 2 ngày.

Báo cáo -> release cho năm bug hoàn tất:
B1 = 5 + 2  = 7 ngày.
B2 = 8 + 4  = 12 ngày.
B3 = 3 + 1  = 4 ngày.
B4 = 20 + 10 = 30 ngày.
B5 = 12 + 3 = 15 ngày.

Sắp xếp: 4, 7, 12, 15, 30.
Median = 12 ngày.
Trung bình = (7 + 12 + 4 + 30 + 15) / 5 = 13,6 ngày.
```

B6 chưa có resolution nên không có duration hoàn tất, chứ không phải duration bằng 0.
Đưa 0 vào sẽ làm quy trình trông nhanh hơn khi còn việc chưa giải quyết.
Chỉ báo thống kê trên năm bug hoàn tất cũng phải ghi giới hạn vì nhóm chưa hoàn tất có thể chứa vấn đề khó hơn.

Kết luận tham khảo: “Trong mẫu sáu bug đã chọn trước, median phản hồi kỹ thuật là 2 ngày; năm bug đã release có median báo cáo đến release 12 ngày, trung bình 13,6 ngày. Một bug còn mở 30 ngày chưa merge/release nên chưa có thời gian hoàn tất và cần theo dõi riêng.”
Không suy một SLA 2 hoặc 12 ngày từ mẫu này.

### 20.3. C — Fork cơ sở 40 ngày công, replacement 34 ngày công

```text
F cơ sở = 8 + 4×3 + 2×5 + 6 + 4
         = 8 + 12 + 10 + 6 + 4 = 40 ngày công.
R cơ sở = 16 + 4×2 + 1×3 + 5 + 2
         = 16 + 8 + 3 + 5 + 2 = 34 ngày công.

F cao = 40 + 12×0,5 = 46 ngày công.
Chênh F cơ sở - R = 6 ngày công.
Chênh F cao - R = 12 ngày công.
```

Replacement có integration ban đầu cao hơn nhưng tổng effort thấp hơn trong hai kịch bản đã cho.
Đó là kết quả của giả định đề, không phải quy luật replacement luôn rẻ hơn fork.
Không có license cost và downtime nên không gọi đây là tổng chi phí tài chính đầy đủ.

Số kỳ vọng không cam kết lịch hotfix; sự cố có thể tập trung và kéo dài đúng lúc team thiếu reviewer.
Cần kiểm quyền phân phối, năng lực native hai platform, độ khó migration, deadline, support vendor, biến thiên sự cố và khả năng bảo toàn dữ liệu.
Nếu R cần một migration chưa qua gate, không dùng lợi thế 6 ngày để bỏ kiểm chứng migration.

### 20.4. D — Consumer chưa nhận implementation iOS có fix

Example dùng path dependency nên chạy source mới, còn consumer resolve implementation iOS `4.1.8` bị constraint giữ lại.
App-facing `4.2.1` không tự chứng minh mọi implementation platform đều có cùng mức sửa lỗi.
Cần xem constraint app-facing, lockfile cuối, package `4.1.9`, source-artifact mapping của release và graph native bên dưới.

Không chỉnh trực tiếp cache registry làm hotfix chính thức vì CI và người khác không nhận được sửa đó theo cùng đầu vào.
Có thể dùng release app-facing cập nhật constraint, override có kiểm soát với artifact phù hợp hoặc fork/patch nội bộ pin rõ theo quy trình đội.
Mỗi cách cần kiểm tổ hợp platform interface và implementation còn tương thích, không chỉ ép version cao hơn.

Đóng bug khi consumer dùng artifact chứa fix, app host từ nguồn phân phối thật pass regression callback lặp và app release smoke có evidence.
Một link PR merged hoặc tag mới là evidence đầu vào, chưa phải kết quả integration.
Nếu còn workaround, ghi thời hạn và trigger để bỏ sau khi dùng release upstream ổn định.

### 20.5. E — Identity của R88 phải giữ nguyên và không chuyển sang B

File của R88 thuộc operation cho A và PA17, có nguy cơ bị gắn vào B/PB20 nếu callback đọc state mutable hiện tại.
Giữ request ID, owner/account identity, receipt identity và session generation từ lúc bắt đầu.
Nếu contract cần, giữ thêm trạng thái import và native handle để cleanup.

Single-completion guard chỉ bảo đảm một lần delivery/transition theo phần state nó bảo vệ.
Nó không xác nhận đúng account, không hủy SDK và không tự xóa file tạm.
Generation check phải ngăn delivery cho phiên mới đồng thời đưa file trễ vào cleanup/recovery được định nghĩa.

```text
R88 started for A/PA17, generation=10.
Logout invalidates generation 10; R88 completes INTERRUPTED once.
B login creates generation 12; it has no ownership of R88.
First late success R88: reject delivery; handle temporary file by policy.
Duplicate late success R88: no second commit/delivery; cleanup is idempotent.
Final: no attachment from R88 is silently attached to B/PB20.
```

Nếu chính sách cho phép phục hồi cho A khi đăng nhập lại, registry recovery phải gắn A và được bảo vệ tương ứng.
Không tự coi file trễ là dữ liệu không có owner hoặc ghi log đường dẫn nhạy cảm để tiện tìm.

### 20.6. F — Có hai lớp artifact chưa được cố định

`pubspec.lock` cố định lớp package được resolver Dart quản lý; nó không tự khóa `capture-core:7.+` hoặc file tải bởi script phụ.
Pin version native loại dải động cho declaration đó; Gradle lock state quản lý graph đã resolve cho configurations được bật.
Verification kiểm byte/chữ ký theo metadata tin cậy, còn file script tải ngoài cần cơ chế kiểm và nguồn riêng nếu chưa được resolver bao phủ.

Thêm checksum của byte thứ Sáu không tự xác thực nguồn nếu byte ban đầu chưa được đối chiếu.
Cần kiểm artifact chính thức, provenance hoặc kênh tin cậy trước khi nhận digest làm chuẩn.
Giữ graph, URL nguồn, version, digest, build/toolchain và log đã lọc của cả hai build để điều tra chênh lệch.

Nếu plugin không cho pin/configure, chọn đóng góp upstream, patch/fork có quản lý, vendor support hoặc thay plugin/SDK.
Không coi việc pin wrapper là đã giải quyết native graph.
Không dùng override một native SDK ngoài support contract mà chưa kiểm các plugin cùng phụ thuộc nó.

### 20.7. G — Dismiss UI không phải cancel operation

Vòng giữ là `coordinator -> session -> onFinish closure -> coordinator`.
Task chờ continuation chỉ được resume trong onFinish, trong khi tài liệu nói callback có thể không tới sau cancel, nên có nguy cơ chờ không kết thúc.
`[weak self]` có thể cắt một cạnh giữ nhưng nếu self biến mất rồi không ai hoàn tất task, consumer vẫn thiếu kết quả.

Thiết kế cancel tham khảo:

1. Đưa start/cancel/finish vào một state machine có isolation rõ.
2. Atomically chuyển running sang cancelled đúng request ID.
3. Resume consumer một lần bằng kết quả cancelled/interrupted theo contract.
4. Gọi SDK cancel ở thread/queue mà SDK yêu cầu.
5. Tháo callback/reference hoặc giữ cleanup owner tối thiểu theo contract SDK.
6. Khi callback trễ tới, không resume lần nữa; xử lý file/handle và giải phóng state.

Fake SDK nên kiểm: không callback sau cancel, success trễ sau cancel và hai callback cùng request.
SDK thật cần một phép kiểm cancel UI theo cách người dùng thực có thể làm, xác nhận resource/presentation và không còn request pending theo scope đã chọn.
Queue trả callback, main-thread UI rule và isolation của pending continuation đều cần ghi, không để một mutable field bị hai queue thay đồng thời.

### 20.8. H — HOLD cho phạm vi phát hành phụ thuộc các unknown

iOS release đang `NOT_RUN`; migration đang `UNKNOWN/NOT_RUN` tùy đã có phép thử hay chưa; quyền phân phối binary đang `UNKNOWN` chờ quy trình tương ứng.
Không gán PASS bằng điểm unit test tốt vì ba câu hỏi là các gate khác loại.
2.000 phiếu chưa đồng bộ làm migration/data recovery trở thành ưu tiên cao hơn chỉnh API cho đẹp.

Trong tuần, xác minh nguồn/quyền dùng và artifact iOS sớm để tránh đầu tư vào candidate không thể phân phối.
Song song theo năng lực đội, dựng fixture file cũ có dữ liệu offline, kiểm migration interrupted và recovery; sau đó ghép consumer release và quyết định.
Không dùng dữ liệu người dùng thật làm fixture nếu không có quy trình cho phép.

Memo tham khảo:

```text
Decision: HOLD cho bản nâng storage S trong phạm vi dữ liệu offline hiện hữu.
Evidence: unit test có; iOS release, migration và quyền binary chưa xác minh.
Risk: có 2.000 phiếu chưa đồng bộ; chưa biết đọc file cũ có bảo toàn dữ liệu.
Owner: storage integration owner cùng reviewer Android/iOS và quy trình cấp phép.
Next output: artifact release, migration/recovery fixture và kết quả quyền phân phối.
Revisit: khi các gate có evidence; nếu hết tuần chưa đủ, giữ storage cũ hoặc giảm scope.
```

Giữ storage cũ chỉ hợp lý nếu nó vẫn đáp ứng yêu cầu phát hành và không có blocker riêng chưa xử lý.
Giảm scope có thể là hoãn phần nâng storage hoặc chỉ thử ở dataset không có dữ liệu tồn đọng với quyết định product rõ; không âm thầm xóa phiếu để làm migration đơn giản.

## 21. Hồ sơ bàn giao và checklist ngắn

### 21.1. Đầu ra tối thiểu của một đánh giá hoàn chỉnh

Một học viên hoặc kỹ sư nên bàn giao một gói đủ cho người khác tiếp nhận:

| Đầu ra | Nội dung cần có |
|---|---|
| Dependency brief | Use case, platform, data, gián đoạn, gate và ưu tiên |
| Ecosystem map | Candidate, fork/vendor gốc và nút native dùng chung |
| Evidence ledger | Claim, package/version/commit/artifact, nguồn và giới hạn |
| Maintenance note | Cửa sổ, mẫu issue/PR, độ trễ release và chủ sở hữu |
| Native review | Findings có trigger, tác động, code path và mức ưu tiên |
| Resolved graph | Các lớp package/native/binary và nguồn đã quản lý |
| Integration report | Build/target, các phép kiểm và trạng thái trung thực |
| Decision record | Chọn gì, vì sao, unknown, TCO, owner và revisit trigger |
| Exit plan | Adapter, dữ liệu, migration và điều kiện rời dependency |

Không cần sao chép toàn bộ repository hoặc hàng nghìn log vào tài liệu chính.
Giữ bản tóm tắt đọc được, trỏ tới artifact evidence có quyền và có retention phù hợp.
Một báo cáo dài nhưng không xác định version thực có thể kém hữu ích hơn hồ sơ ngắn có truy vết.

### 21.2. Checklist trước khi chấp nhận dependency native

- [ ] Brief mô tả hành vi người dùng cần hoàn thành và các tình huống gián đoạn quan trọng.
- [ ] Gate được tách khỏi ưu tiên; UNKNOWN không bị biến thành N/A hoặc PASS.
- [ ] Registry, repository và artifact release đã được đối chiếu trong phạm vi cần thiết.
- [ ] Package version và implementation từng platform được ghi rõ.
- [ ] Native/transitive graph cuối đã được xem, gồm binary tải ngoài resolver nếu có.
- [ ] Pin/lock/verification được hiểu và áp dụng theo cơ chế build thực dùng.
- [ ] Có build consumer từ artifact phân phối thật cho target phát hành.
- [ ] Native review lần theo một thao tác quan trọng tới success/error/cancel/cleanup.
- [ ] Host/runtime lifetime, callback trễ và request đồng thời có contract rõ.
- [ ] Thread/queue, completion tối đa một lần và cancellation được kiểm phù hợp.
- [ ] File, database, migration và account ownership có owner ở từng boundary.
- [ ] Dữ liệu SDK nhìn thấy, lưu và gửi đi được inventory theo scope sản phẩm.
- [ ] Quyền dùng/phân phối được xử lý qua quy trình của tổ chức, không suy từ repository public.
- [ ] Maintenance evidence dựa trên mẫu và thời gian có giải thích.
- [ ] Fix đã merge được phân biệt với fix đã vào artifact consumer.
- [ ] Có native reviewer và owner cập nhật/incident cho dependency quan trọng.
- [ ] Workaround/fork có source, regression, thời hạn và exit criteria.
- [ ] TCO có đơn vị, horizon, giả định và khoảng không chắc chắn.
- [ ] Integration report phân biệt NOT_RUN, UNKNOWN, FAILED và VERIFIED.
- [ ] Quyết định có giới hạn scope, người chịu trách nhiệm và trigger xem lại.

Checklist là công cụ nhắc việc cho đánh giá, không có nghĩa các mục trong bài đã được thực thi.
Nếu một gate không đạt, scorecard đẹp hoặc phần lớn ô được tick không làm gate đó tự biến mất.
Nếu một mục không thuộc scope, ghi lý do để lần đánh giá sau không phải đoán.

### 21.3. Câu hỏi tự kiểm trước khi trình bày

Có thể trả lời rõ ba câu sau bằng evidence của hồ sơ hay chưa?

1. **Nếu dependency hỏng vào ngày phát hành, ai có thể xác định artifact và sửa hoặc thay phần bị ảnh hưởng?**
2. **Nếu người dùng bị gián đoạn giữa thao tác, tài nguyên và dữ liệu của họ thuộc ai, còn lại ở đâu và được khôi phục thế nào?**
3. **Nếu phải rời dependency sau một năm, chi phí lớn nằm ở API, dữ liệu hay năng lực bảo trì?**

Nếu câu trả lời chỉ là “cộng đồng sẽ sửa”, “SDK tự lo” hoặc “có plugin khác”, hồ sơ chưa chỉ ra ownership cụ thể.
Bổ sung evidence và phạm vi trách nhiệm trước khi biến sự thuận tiện tích hợp thành cam kết sản phẩm.

## 22. Tài liệu đối chiếu và cách tiếp tục học

Các nguồn sau đã được mở khi soạn ngày 15/12/2026 để đối chiếu các khái niệm tương ứng.
Tài liệu trên nhánh hiện hành thay đổi; khi triển khai cần chọn đúng version của framework, build tool và platform mà dự án sử dụng.
Những đoạn code trong bài là skeleton hoặc ví dụ review, không phải project đã build và không phải evidence của một package thật.

| Chủ đề | Nguồn chính thức | Cách dùng trong đánh giá |
|---|---|---|
| Flutter package/plugin và federation | [Developing packages and plugins](https://docs.flutter.dev/packages-and-plugins/developing-packages) | Xác định các package/implementation và lifetime plugin |
| React Native native surface | [Native Platform](https://reactnative.dev/docs/native-platform) | Phân biệt module/component và xem tình trạng API theo version |
| Android dependency declaration | [Add build dependencies](https://developer.android.com/build/dependencies) | Đọc cấu hình dependency và trục build native |
| Gradle resolved versions | [Locking versions](https://docs.gradle.org/current/userguide/dependency_locking.html) | Cố định graph ở configurations được quản lý |
| Gradle artifact checks | [Dependency verification](https://docs.gradle.org/current/userguide/dependency_verification.html) | Hiểu metadata checksum/chữ ký và trust bootstrap |
| Apple binary variants | [Creating a multiplatform binary framework bundle](https://developer.apple.com/documentation/xcode/creating-a-multiplatform-binary-framework-bundle) | Kiểm platform/device/simulator variants cần phân phối |
| Apple SDK privacy requirements | [Third-party SDK requirements](https://developer.apple.com/support/third-party-SDK-requirements/) | Kiểm phạm vi manifest/chữ ký và trách nhiệm app theo thời điểm nộp |
| Dart package publication | [Publishing packages](https://dart.dev/tools/pub/publishing) | Hiểu package được phát hành và thông tin nguồn/phân phối |

Khi thực hành, chọn một plugin app đang dùng hoặc một candidate giả định được người hướng dẫn cung cấp.
Lập brief nhỏ, truy graph tới native SDK, đọc một đường thao tác quan trọng và ghi ít nhất một finding hoặc một invariant đã xác minh.
Sau đó thực hiện phép kiểm có thể bác bỏ claim quan trọng nhất thay vì chỉ lặp demo thành công.

Đánh giá hệ sinh thái plugin tốt là một cách làm rõ sự phụ thuộc và khả năng chịu trách nhiệm.
Một lựa chọn phù hợp phải có implementation Android/iOS đúng scope, artifact truy được, dữ liệu có owner, quy trình nhận sửa lỗi và lối thoát thực tế.
Số sao, tốc độ dựng demo và phần trăm code dùng chung là thông tin phụ trợ; quyết định phát hành cần bằng chứng của phiên bản mà app thật sự mang tới người dùng.
