# Phân biệt hủy deployment chưa phát hành với xóa một phiên bản trên Central

Khi phát hành thư viện JVM, publisher có thể tải một deployment bundle lên Central Publisher Portal, chờ kiểm tra, rồi quyết định công bố. Trong khoảng thời gian trước khi công bố, một deployment có thể được giữ lại để sửa lỗi hoặc bị drop nếu nhóm không muốn phát hành. Nhưng sau khi component đã được công bố lên Maven Central, publisher thông thường không thể xóa, thay thế hay chỉnh sửa file của version đó.

Ví dụ, nhóm upload bundle của `com.example:order-client:2.1.0`. Portal báo `VALIDATED`, nghĩa là bundle đã qua validation nhưng vẫn đang chờ quyết định publish nếu dùng chế độ user-managed. Reviewer phát hiện Javadoc sai và quyết định không phát hành. Nhóm có thể drop deployment chưa publish, sửa build và gửi bundle mới. Nếu nhóm đã bấm Publish và deployment chuyển sang `PUBLISHING` hoặc `PUBLISHED`, thao tác drop trước đó không còn là cách để thu hồi version đã công bố.

**Cần phân biệt hai đối tượng: deployment đang nằm trong quy trình phát hành của Portal và component/version đã được đồng bộ lên Maven Central.** Drop đối tượng thứ nhất trước khi publish không đồng nghĩa xóa được đối tượng thứ hai sau khi publish.

Bài thuộc chương **Vòng đời triển khai**, tập trung vào trạng thái deployment, thời điểm có thể drop, giới hạn xóa component đã phát hành, cách xử lý bundle sai và quy trình phục hồi để giữ Maven Central ổn định.

## 1. Hai đối tượng có vòng đời khác nhau

Trong Central Publishing Portal, một lần upload bundle tạo ra một **deployment** có deployment ID riêng. Deployment đại diện cho lần gửi bundle và quá trình validation/publishing của lần đó.

Sau khi được công bố, các component bên trong bundle trở thành nội dung của Maven Central, được nhận diện bằng GAV như `com.example:order-client:2.1.0`. Consumer truy cập component qua tọa độ Maven và có thể cache chúng trong local repository hoặc repository manager của tổ chức.

| Đối tượng | Được quản lý ở đâu? | Có thể drop/xóa theo quy trình thông thường? |
|---|---|---|
| Deployment chưa được công bố | Central Publisher Portal | Có thể drop ở những trạng thái được Portal/API hỗ trợ |
| Deployment đang validation hoặc publishing | Central Publisher Portal | Không nên giả định có thể hủy tức thì; phải kiểm tra trạng thái và thao tác được hỗ trợ |
| Component đã PUBLISHED | Maven Central | Không thể sửa, cập nhật hoặc xóa theo chính sách thông thường |
| Bản cache của consumer | Máy developer hoặc repository manager riêng | Có thể được quản lý theo chính sách cache của bên sử dụng, không làm thay đổi Maven Central |

Tên gọi “drop deployment” thường khiến người mới hiểu nhầm là xóa một version đã phát hành. Thực tế, thao tác này áp dụng cho deployment còn ở quy trình Portal và chưa hoàn tất công bố. Một version đã có trên Central chịu chính sách bất biến riêng.

### 1.1. Vì sao Central giữ component đã phát hành bất biến?

Maven và các build tool dựa trên giả định rằng release version là bất biến. Khi một consumer tải `order-client:2.1.0`, Maven có thể lưu file vào local repository. Một repository manager cũng có thể cache artifact cho nhiều nhóm hoặc pipeline.

Nếu publisher thay file JAR hoặc POM dưới cùng GAV sau đó, hai consumer cùng khai báo version có thể nhận nội dung khác nhau tùy thời điểm tải/cache. Điều này làm giảm khả năng tái lập build và có thể phá vỡ hệ thống đang phụ thuộc vào bản cũ.

Vì vậy, Central yêu cầu phát hành version mới để sửa nội dung đã công bố. Nếu `2.1.0` có lỗi, publisher có thể phát hành `2.1.1` hoặc version mới phù hợp với chính sách versioning của dự án; không sửa file của `2.1.0` tại chỗ.

## 2. Vòng đời deployment trên Central Publisher Portal

Portal Publisher API công bố các trạng thái deployment sau:

| Trạng thái | Ý nghĩa | Hành động phù hợp |
|---|---|---|
| `PENDING` | Bundle đã upload và đang chờ validation service xử lý | Theo dõi trạng thái |
| `VALIDATING` | Validation service đang kiểm tra bundle | Chờ kết quả; chưa kết luận đã được công bố |
| `VALIDATED` | Bundle đã qua validation và chờ publisher bấm Publish nếu dùng user-managed | Review kết quả; Publish hoặc Drop |
| `PUBLISHING` | Deployment đã được yêu cầu công bố và đang đồng bộ lên Maven Central | Theo dõi cho đến trạng thái cuối |
| `PUBLISHED` | Deployment đã được công bố thành công lên Maven Central | Kiểm tra component; không thể drop để thu hồi version |
| `FAILED` | Validation hoặc publishing gặp lỗi; chi tiết có thể nằm trong trường errors | Đọc lỗi, sửa bundle hoặc giữ deployment để yêu cầu hỗ trợ |

Luồng user-managed thường có dạng:

~~~mermaid
flowchart TD
    A["Upload bundle"] --> B["PENDING"]
    B --> C["VALIDATING"]
    C --> D{"Validation"}
    D -->|"Có lỗi"| E["FAILED"]
    D -->|"Đạt"| F["VALIDATED"]
    F --> G{"Quyết định publisher"}
    G -->|"Không phát hành"| H["DROP deployment"]
    G -->|"Phát hành"| I["PUBLISHING"]
    I --> J{"Kết quả đồng bộ"}
    J -->|"Thành công"| K["PUBLISHED"]
    J -->|"Lỗi"| E
~~~

Sơ đồ mô tả các trạng thái chính. Trong chế độ automatic publishing, deployment có thể tự chuyển sang `PUBLISHING` sau khi validation đạt, không chờ thao tác Publish thủ công. Vì vậy, chế độ upload phải được chọn phù hợp với mức kiểm soát mà nhóm cần.

### 2.1. `VALIDATED` chưa có nghĩa là version đã nằm trên Central

`VALIDATED` chỉ xác nhận bundle vượt qua các bước validation của Portal. Với deployment user-managed, publisher vẫn phải thực hiện hành động Publish. Khi chưa publish, consumer chưa thể xem deployment đó như một release đã có sẵn trên Maven Central.

Đây là thời điểm phù hợp để thực hiện review cuối:

- Kiểm tra deployment name và GAV.
- Đọc validation result.
- Xác nhận POM, JAR, sources/Javadoc và chữ ký thuộc đúng release.
- Kiểm tra commit/tag và người phê duyệt.
- Quyết định Publish hoặc Drop.

Nếu reviewer phát hiện sai version, sai POM, nhầm artifact hoặc thiếu chữ ký khi deployment vẫn ở `VALIDATED`, hãy drop deployment và tạo bundle sửa đúng.

### 2.2. `PUBLISHING` là giai đoạn không nên xem như có thể hủy

Sau khi publisher yêu cầu Publish, Portal chuyển deployment sang `PUBLISHING` trong lúc đồng bộ component lên Central. Tài liệu API mô tả thao tác Drop cho deployment ở trạng thái `VALIDATED` hoặc `FAILED`; không nên coi DELETE deployment là một cơ chế hủy đáng tin cậy khi trạng thái đã là `PUBLISHING`.

Nếu phát hiện vấn đề sau khi đã bắt đầu publishing:

1. Kiểm tra trạng thái deployment và lỗi trả về.
2. Không gửi lặp lại cùng bundle một cách vội vàng.
3. Theo dõi xem deployment thành `PUBLISHED` hay `FAILED`.
4. Nếu kết quả không rõ ràng hoặc có dấu hiệu đồng bộ một phần, đối chiếu GAV trên Central và liên hệ Central Support khi cần.

Không suy ra rằng bấm Publish có thể được hoàn tác chỉ vì giao diện vẫn hiển thị deployment trong lịch sử.

## 3. Drop deployment chưa phát hành khi nào?

Drop phù hợp khi deployment không còn được dự định công bố và Portal cho phép thao tác ở trạng thái hiện tại.

Các tình huống thường gặp:

- Bundle đã `VALIDATED` nhưng reviewer phát hiện sai POM, version, license, JAR hoặc sources/Javadoc.
- Có một deployment hợp lệ nhưng nhóm quyết định hoãn hoặc hủy release.
- Deployment `FAILED` do validation và nhóm không cần giữ dữ liệu để yêu cầu hỗ trợ.
- Một deployment trùng lặp được tạo nhầm và chưa được publish.

Drop loại bỏ deployment khỏi quy trình phát hành theo cơ chế Portal. Nó không xóa namespace, không xóa tài khoản publisher và không xóa những version khác đã được công bố.

### 3.1. Kiểm tra trạng thái trước khi drop

Trước khi thao tác, xác nhận:

1. Đúng deployment ID và deployment name.
2. Deployment đang ở trạng thái Portal cho phép Drop.
3. Deployment chưa chuyển sang `PUBLISHING` hoặc `PUBLISHED`.
4. Không cần giữ bundle/log để Sonatype hỗ trợ điều tra.
5. Không có người khác đang review hoặc chuẩn bị publish cùng deployment.

Không chọn deployment chỉ dựa vào tên hiển thị nếu có nhiều lần upload cùng tên. Dùng deployment ID và GAV trong chi tiết deployment để tránh drop nhầm.

### 3.2. Drop trong giao diện Portal

Với deployment ở trạng thái có thể drop:

1. Mở Central Publisher Portal và vào tab Deployments.
2. Chọn đúng deployment.
3. Kiểm tra deployment ID, tên và trạng thái.
4. Đọc validation result nếu deployment đã được kiểm tra.
5. Chọn hành động Drop và xác nhận theo giao diện.
6. Ghi nhận kết quả và tạo deployment mới nếu cần tiếp tục phát hành.

Nhãn và vị trí điều khiển có thể thay đổi theo giao diện Portal. Hãy xác nhận đúng deployment trước khi thực hiện vì thao tác drop là hành động loại bỏ deployment chưa publish.

## 4. Drop deployment bằng Portal Publisher API

Portal Publisher API cung cấp endpoint để kiểm tra trạng thái, publish hoặc drop deployment. Các thao tác cần xác thực bằng user token theo tài liệu API.

| Mục đích | HTTP method và endpoint | Điều kiện |
|---|---|---|
| Đọc trạng thái | `POST /api/v1/publisher/status?id=<deploymentId>` | Có deployment ID |
| Publish deployment | `POST /api/v1/publisher/deployment/<deploymentId>` | Deployment ở `VALIDATED` |
| Drop deployment | `DELETE /api/v1/publisher/deployment/<deploymentId>` | Deployment ở `VALIDATED` hoặc `FAILED` theo API docs |

Ví dụ endpoint drop:

~~~text
DELETE https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>
~~~

API trả về HTTP `204` khi yêu cầu được xử lý thành công theo ví dụ trong tài liệu. Mã phản hồi thành công cho thao tác drop không có nghĩa component đã từng được phát hành rồi bị xóa; endpoint này thao tác với deployment chưa công bố.

Không nhầm endpoint drop deployment của Portal với API drop repository của OSSRH Staging cũ. Đây là hai dịch vụ và hai loại đối tượng khác nhau.

### 4.1. Không drop deployment FAILED nếu cần Sonatype điều tra

Tài liệu Portal API lưu ý rằng nếu publisher đang yêu cầu hỗ trợ cho một deployment `FAILED` thì không nên drop nó, vì các file gắn với deployment thường hữu ích cho việc xử lý ticket.

Quy trình nên là:

- Đọc trường `errors` và lưu thông tin lỗi.
- Ghi deployment ID, thời điểm, GAV và log liên quan.
- Nếu cần Central Support điều tra, giữ nguyên deployment.
- Chỉ drop khi nhóm đã xác định không cần dữ liệu đó cho việc hỗ trợ và deployment vẫn ở trạng thái cho phép.

Đừng xóa bằng chứng trước khi hiểu lỗi. Một deployment FAILED do cấu hình bundle khác với lỗi do dịch vụ Portal hoặc đồng bộ publishing.

## 5. Automatic publishing và user-managed publishing

Portal hỗ trợ hai chế độ phát hành chính qua tham số `publishingType`:

| Chế độ | Hành vi | Phù hợp khi |
|---|---|---|
| `USER_MANAGED` | Upload, validation, sau đó chờ publisher quyết định Publish thủ công | Cần review cuối hoặc phê duyệt của người phát hành |
| `AUTOMATIC` | Tự chuyển sang publish sau khi validation đạt | Pipeline đã có gate đầy đủ và nhóm chấp nhận tự động công bố |

`USER_MANAGED` là chế độ mặc định của Publisher API. Trong chế độ này, deployment có thể ở `VALIDATED` để chờ quyết định. Với `AUTOMATIC`, nếu validation đạt, quá trình publish có thể bắt đầu mà không có khoảng dừng cho review thủ công.

### 5.1. Chọn chế độ theo mức kiểm soát

Nếu quy trình mới triển khai, thư viện có rủi ro tương thích cao hoặc cần người review metadata, user-managed giúp nhóm có điểm dừng trước khi công bố.

Nếu pipeline đã kiểm tra source revision, GAV, POM, artifact, chữ ký, dependency, provenance và consumer test, automatic publishing có thể giảm thao tác thủ công. Tuy nhiên, phải hiểu rằng khi Portal chuyển sang `PUBLISHING`, nhóm đã đi qua ranh giới quyết định công bố.

Không bật auto-publish chỉ để rút ngắn pipeline mà chưa xác định ai chịu trách nhiệm khi bundle sai.

### 5.2. Cấu hình Maven plugin có thể tự publish

Với Central Publishing Maven Plugin, tùy phiên bản và cấu hình, thuộc tính `autoPublish` quyết định plugin có tự công bố deployment sau validation hay không. Mặc định và các tham số có thể thay đổi theo phiên bản plugin; cần kiểm tra tài liệu đúng phiên bản đang dùng.

Một pipeline muốn có điểm review thủ công nên cấu hình hành vi phù hợp với user-managed. Pipeline tự động phải có release gate trước lệnh publish, vì việc tự động hóa không tạo thêm khả năng rollback sau khi component đã được công bố.

## 6. Nếu validation thất bại, sửa bundle và gửi deployment mới

`FAILED` không đồng nghĩa version đã được phát hành. Hãy đọc loại lỗi và xác định deployment thất bại ở bước nào.

Các nhóm lỗi thường gặp:

| Lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Metadata | POM thiếu trường bắt buộc hoặc GAV không hợp lệ | Sửa POM và build lại bundle |
| Signature | Thiếu chữ ký hoặc chữ ký không khớp file | Ký lại các file sau khi hoàn tất nội dung |
| Checksum | Checksum thiếu hoặc không đúng | Tạo lại checksum từ file cuối |
| Namespace/permission | Namespace chưa được xác minh hoặc tài khoản không có quyền publish | Kiểm tra namespace và quyền publisher |
| Bundle layout | Sai Maven repository layout hoặc archive không hợp lệ | Sửa cấu trúc bundle |
| Publishing/service | Lỗi trong quá trình đồng bộ hoặc dịch vụ | Giữ deployment, thu thập lỗi và liên hệ hỗ trợ nếu cần |

Quy trình sửa:

1. Giữ deployment FAILED nếu cần mở yêu cầu hỗ trợ.
2. Lưu deployment ID và lỗi cụ thể.
3. Sửa source/POM/build pipeline ở repository.
4. Tạo lại toàn bộ bundle từ cùng release source revision đã duyệt.
5. Kiểm tra GAV, POM, JAR, sources/Javadoc, chữ ký và checksum.
6. Upload bundle sửa thành một deployment mới.
7. Theo dõi trạng thái mới đến `VALIDATED` hoặc `PUBLISHED` theo chế độ đã chọn.

Mỗi lần upload tạo deployment ID riêng. Đừng giả định có thể thay nội dung file bên trong deployment đã upload; hãy tạo bundle mới sau khi sửa.

### 6.1. Có cần tăng version sau một deployment FAILED không?

Nếu deployment chưa từng được công bố và chưa có component nào được phát hành cho GAV đó, nhóm có thể sửa bundle rồi gửi một deployment mới cho release dự định. Không cần tăng version chỉ vì lần validation trước thất bại.

Tuy nhiên, nếu deployment đã chuyển sang `PUBLISHING` rồi `FAILED`, không nên tự động giả định mọi component đều chưa được đồng bộ. Kiểm tra lỗi, trạng thái và các đường dẫn component; nếu kết quả không rõ, liên hệ Central Support trước khi gửi lại cùng GAV.

Nếu GAV đã `PUBLISHED`, mọi thay đổi nội dung phải được phát hành dưới version mới.

## 7. Sau PUBLISHED: không thể xóa hoặc sửa version trên Central

FAQ chính thức của Sonatype nêu rõ: component đã release/publish lên Central không thể bị thay đổi, sửa, xóa, gỡ bỏ hoặc cập nhật. Nếu artifact có lỗi, publisher cần phát hành version mới.

Ví dụ:

| Sự cố sau publish | Cách xử lý |
|---|---|
| JAR có bug | Sửa code và phát hành version mới |
| POM thiếu dependency | Cập nhật metadata và phát hành version mới |
| Sources JAR không khớp JAR | Tạo sources đúng và phát hành version mới |
| Javadoc sai | Sửa docs và phát hành version mới |
| Chữ ký hoặc metadata cần thay đổi | Tạo bundle mới cho version mới và ký lại |
| Release dùng nhầm GAV | Phát hành version đúng theo kế hoạch, ghi rõ version cũ có lỗi/không nên dùng |

Không thể dùng Drop trong Portal để xóa component đã được công bố. Việc xóa deployment khỏi lịch sử Portal, nếu có thể thực hiện với một deployment chưa publish, không tác động đến version khác hoặc biến một version PUBLISHED thành chưa từng tồn tại.

### 7.1. Tại sao không cho phép thay file cùng GAV?

Giả sử consumer A đã tải `order-client:2.1.0` vào local Maven repository trước khi publisher sửa JAR. Consumer B tải cùng GAV sau khi file bị thay. Hai hệ thống có thể chạy hai bytecode khác nhau dù khai báo dependency giống hệt nhau.

Repository manager cũng có thể cache nội dung cũ. Nếu artifact thay đổi theo thời gian, build không còn tái lập và điều tra lỗi trở nên khó khăn.

Tính bất biến giúp GAV có ý nghĩa ổn định: cùng một tọa độ release đại diện cho cùng nội dung đã công bố.

### 7.2. Phát hành version sửa lỗi

Khi version đã publish có lỗi:

1. Xác định phạm vi ảnh hưởng và GAV bị lỗi.
2. Sửa source, POM hoặc build configuration.
3. Chạy test và kiểm tra consumer.
4. Tăng version theo chính sách versioning của dự án.
5. Tạo bundle mới, ký và kiểm chứng lại.
6. Publish version mới.
7. Cập nhật release notes, tài liệu và hướng dẫn người dùng chuyển sang version mới.
8. Nếu version cũ có rủi ro, công bố cảnh báo qua kênh dự án.

Không phát hành lại cùng GAV với nội dung đã thay đổi. Đối với lỗi bảo mật nghiêm trọng hoặc tình huống đặc biệt cần xem xét can thiệp, liên hệ Central Support và tuân thủ quy trình xử lý chính thức; không coi việc yêu cầu hỗ trợ là quyền xóa version thông thường.

## 8. Deployment history được dọn sau 90 ngày không có nghĩa component bị xóa

Central Publisher Portal nêu rằng các deployment hiển thị trong tab Deployments sẽ được dọn sau 90 ngày. Đây là chính sách lưu giữ lịch sử deployment trong Portal.

Cần phân biệt:

- Deployment record là bản ghi theo dõi lần upload và validation/publishing.
- Component đã PUBLISHED là artifact được lưu trên Maven Central theo GAV.
- Việc dọn deployment history không phải thao tác gỡ component đã công bố.

Do đó, nếu một deployment PUBLISHED không còn xuất hiện trong danh sách Portal sau thời gian lưu giữ, điều đó không có nghĩa version đã bị xóa khỏi Central.

Để phục vụ kiểm toán, nhóm nên lưu bên ngoài Portal những thông tin cần thiết:

- Deployment ID và deployment name.
- GAV của từng component.
- Commit/tag hoặc source revision.
- Checksum và trạng thái chữ ký.
- Thời điểm upload, validation và publish.
- Kết quả release gate và consumer verification.
- Người/phê duyệt hoặc workflow run liên quan.

Không dựa hoàn toàn vào lịch sử UI để làm hồ sơ phát hành lâu dài.

## 9. Phân biệt Central Publisher Portal với OSSRH Staging API cũ

Một số dự án đã chuyển từ OSSRH sang Central Publisher Portal nhưng vẫn dùng tích hợp tương thích cũ. Cần nhận biết hệ thống đang thao tác.

| Hệ thống | Đối tượng | Ý nghĩa Drop |
|---|---|---|
| Central Publisher Portal | Deployment bundle có deployment ID | Drop deployment chưa công bố theo trạng thái Portal |
| OSSRH/Nexus Staging | Staging repository có repository key | Drop staging repository trước khi chuyển nội dung sang Portal hoặc trước release |
| Maven Central Repository | Component đã công bố theo GAV | Không hỗ trợ publisher thông thường xóa/sửa version đã publish |

OSSRH Staging API có endpoint riêng như `DELETE /manual/drop/repository/<repository key>`. Endpoint này dọn một staging repository trong quy trình tương thích cũ. Nó không phải endpoint xóa version trên Maven Central.

Sonatype cũng phân biệt rõ Central Publisher Portal và OSSRH Staging API là hai dịch vụ khác nhau. Drop deployment trên Portal không tự drop repository còn tồn tại ở OSSRH Staging; ngược lại, drop staging repository không xóa component đã được công bố trên Central.

Nếu pipeline cũ dùng Nexus Repository Manager Staging Plugin hoặc Staging API, hãy xác định chính xác nơi staging repository đang tồn tại trước khi cleanup. Không gọi API drop của hệ thống này với ID của hệ thống kia.

## 10. Tình huống thực tế và cách xử lý

### Tình huống A: Bundle đã VALIDATED nhưng phát hiện nhầm version

Nhóm upload bundle `2.1.0` nhưng POM trong bundle khai báo `2.0.0`. Deployment vẫn ở `VALIDATED`.

**Xử lý:** Không bấm Publish. Xác nhận đúng deployment ID, drop deployment chưa publish, sửa version trong build/POM, tạo bundle mới và upload lại. Nếu GAV `2.1.0` chưa được publish, có thể tiếp tục dùng version đó cho bundle đúng.

### Tình huống B: Deployment FAILED do thiếu chữ ký

Portal báo thiếu chữ ký cho sources JAR.

**Xử lý:** Giữ deployment nếu cần gửi support; kiểm tra bước tạo sources và ký; ký lại đúng file cuối cùng; tạo bundle mới và upload lại. Không dùng lại chữ ký được tạo trước khi file sources thay đổi.

### Tình huống C: Đã bấm Publish và trạng thái là PUBLISHING

Sau khi publish, reviewer phát hiện Javadoc sai.

**Xử lý:** Không coi thao tác Drop là rollback. Theo dõi deployment đến trạng thái cuối, kiểm tra component đã được đồng bộ chưa và chuẩn bị version sửa lỗi nếu đã publish. Nếu trạng thái lỗi hoặc không rõ, thu thập deployment ID và liên hệ Central Support.

### Tình huống D: Version đã PUBLISHED nhưng JAR có bug

Consumer báo lỗi trong `order-client:2.1.0`.

**Xử lý:** Không cố upload lại JAR khác dưới GAV `2.1.0`. Sửa mã, kiểm thử và phát hành version mới, ví dụ `2.1.1` nếu phù hợp. Cập nhật release notes và hướng dẫn consumer nâng cấp.

### Tình huống E: Deployment cũ biến mất khỏi tab Deployments

Nhóm tìm deployment đã publish từ vài tháng trước nhưng không còn thấy trong Portal.

**Xử lý:** Kiểm tra hồ sơ release đã lưu và truy cập component theo GAV trên Maven Central. Việc Portal dọn deployment history sau thời hạn lưu giữ không có nghĩa component đã bị gỡ khỏi repository.

## 11. Checklist trước khi Publish

Trước khi bấm Publish hoặc bật automatic publishing, reviewer nên xác nhận:

- [ ] Đúng deployment ID, deployment name và GAV.
- [ ] Trạng thái đang là `VALIDATED`.
- [ ] POM, JAR, sources/Javadoc và chữ ký thuộc cùng source revision.
- [ ] Không có file nội bộ, secret hoặc artifact thừa.
- [ ] Dependency và parent có thể phân giải từ consumer.
- [ ] Release version chưa từng được publish với nội dung khác.
- [ ] Validation result không có lỗi chưa xử lý.
- [ ] Có người chịu trách nhiệm phê duyệt phát hành.
- [ ] Pipeline dùng đúng chế độ user-managed hoặc automatic theo chủ đích.
- [ ] Deployment ID và bằng chứng release được lưu lại.

Trước khi Drop:

- [ ] Đúng deployment ID và trạng thái cho phép Drop.
- [ ] Deployment chưa chuyển sang PUBLISHING/PUBLISHED.
- [ ] Không cần giữ deployment FAILED cho yêu cầu hỗ trợ.
- [ ] Đã lưu lỗi và thông tin cần điều tra.
- [ ] Có kế hoạch tạo deployment mới nếu tiếp tục phát hành.

Sau PUBLISHED:

- [ ] Kiểm tra GAV và file trên Central.
- [ ] Thử resolve dependency từ consumer sạch.
- [ ] Lưu deployment ID, commit/tag và kết quả kiểm thử.
- [ ] Nếu có lỗi nội dung, chuẩn bị version mới thay vì tìm cách sửa version cũ.

## 12. Bài tập thực hành

Một nhóm phát hành `com.example:order-client:2.1.0` và gặp ba tình huống:

- Deployment A đang `VALIDATED` nhưng reviewer phát hiện thiếu dependency trong POM.
- Deployment B đang `FAILED` do lỗi chữ ký; nhóm đã mở ticket yêu cầu Central Support điều tra.
- Deployment C đã `PUBLISHED` nhưng JAR chứa một bug nghiêm trọng.

Hãy xác định:

1. Deployment A nên Publish hay Drop? Vì sao?
2. Có nên Drop deployment B ngay sau khi mở ticket không?
3. Có thể dùng Portal API DELETE để xóa deployment C không?
4. Với C, nhóm cần làm gì để sửa lỗi cho consumer?
5. Nếu một deployment PUBLISHED biến mất khỏi tab Deployments sau 90 ngày, có thể kết luận version đã bị xóa không?
6. Nếu hệ thống cũ còn một OSSRH staging repository, endpoint drop của staging có xóa được component đã publish trên Central không?

**Gợi ý:** Drop A khi còn VALIDATED, sửa POM và tạo deployment mới. Giữ B để dữ liệu còn phục vụ support. C đã PUBLISHED nên không thể sửa/xóa theo quy trình thông thường; phát hành version mới. Việc dọn deployment history không xóa component. OSSRH staging và Portal là hai dịch vụ khác nhau.

Vòng đời triển khai có một ranh giới quan trọng: **trước khi publish, publisher có thể drop deployment nếu trạng thái cho phép; sau khi component đã PUBLISHED lên Maven Central, version đó là bất biến và lỗi phải được xử lý bằng một version mới**. Kiểm tra deployment ID, trạng thái Portal và GAV trước mỗi hành động giúp tránh nhầm thao tác cleanup với việc thu hồi một release mà consumer đã có thể sử dụng.

## Tài liệu tham khảo chính thức

- [Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/) — trạng thái validation, thao tác Publish/Drop và thời gian lưu deployment history.
- [Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — trạng thái deployment và điều kiện API publish/drop.
- [Can I change, modify, delete, remove, or update a component on Central?](https://central.sonatype.org/faq/can-i-change-a-component/) — chính sách bất biến sau khi publish.
- [OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/) — khác biệt giữa staging API cũ và Central Publisher Portal.
- [Sonatype Support](https://central.sonatype.org/pages/support/) — kênh hỗ trợ khi validation hoặc publishing gặp lỗi.
