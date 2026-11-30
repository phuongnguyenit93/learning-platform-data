# Sửa lỗi bằng một deployment mới khi gói chưa đạt yêu cầu

Một bundle gửi lên Maven Central có thể bị từ chối vì POM thiếu metadata, sai tọa độ, thiếu sources/Javadoc, chữ ký không hợp lệ, checksum sai hoặc cấu trúc archive không đúng. Khi đó, cách xử lý đúng là đọc kết quả validation, sửa build ở workspace, tạo lại bundle và gửi **một deployment mới**.

Central Publisher Portal không cho chỉnh sửa nội dung của deployment đã upload như thể đó là một thư mục staging có thể ghi đè. Mỗi lần upload tạo một deployment riêng và có một deployment ID riêng. Deployment cũ giữ lại kết quả và bằng chứng của lần thử trước; deployment mới mang bundle đã sửa để Portal validation lại.

Bài học thuộc chương **Vòng đời triển khai** của dịch vụ quản lý vòng đời thư viện JVM. Trọng tâm là phân loại lỗi, sửa bundle ở nguồn, gửi deployment mới, lưu ID mới, xử lý deployment cũ và phân biệt trường hợp chưa publish với artifact đã công khai.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt lỗi upload, lỗi validation và lỗi publish.
2. Đọc trạng thái deployment cùng Validation Results hoặc trường errors để tìm nguyên nhân.
3. Sửa POM, artifact, chữ ký, checksum hoặc Maven Repository Layout tại nguồn.
4. Tạo lại bundle hoàn chỉnh và xác minh trước khi gửi.
5. Upload bundle đã sửa thành một deployment mới và lưu deployment ID mới.
6. Quyết định khi nào giữ deployment FAILED để hỗ trợ điều tra và khi nào có thể drop.
7. Phân biệt việc sửa một release chưa từng công khai với việc sửa component đã PUBLISHED.
8. Thiết kế vòng lặp CI/CD có khả năng truy vết, tránh retry mù quáng và tránh ghi đè GAV đã phát hành.

## 2. Vì sao phải tạo deployment mới?

Portal xử lý mỗi lần upload như một deployment độc lập. Sau khi nhận bundle, Portal validation các component. Nếu bundle không đáp ứng yêu cầu, deployment chuyển sang `FAILED` và phần **Validation Results** cho biết các kiểm tra nào không đạt.

Hướng dẫn Central Publisher Portal nêu rõ: sau khi xử lý các vấn đề trong local build, publisher có thể gửi lại bằng thao tác **Publish Component** để bắt đầu một deployment mới với ZIP đã cập nhật. Deployment mới có ID mới; lịch sử của lần thử trước vẫn giúp nhóm xác định lỗi đã xảy ra ở đâu. [Sonatype — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/)

```mermaid
flowchart TD
    A["Build và tạo bundle lần 1"] --> B["Upload deployment D1"]
    B --> C["Portal validation"]
    C --> D{"Validation đạt?"}
    D -->|"Không"| E["D1 = FAILED<br/>Đọc Validation Results / errors"]
    E --> F["Sửa POM, source hoặc cấu hình build"]
    F --> G["Build lại và tạo bundle mới"]
    G --> H["Upload deployment D2"]
    H --> I["D2 có deployment ID mới"]
    I --> J["Portal validation lại"]
    J --> K{"Validation đạt?"}
    K -->|"Không"| E
    K -->|"Có"| L["VALIDATED"]
    L --> M["Publish thủ công hoặc tự động"]
    M --> N["PUBLISHED"]
```

Ví dụ:

| Lần thử | GAV dự kiến | Deployment ID | Kết quả |
| --- | --- | --- | --- |
| Lần 1 | `com.acme.platform:telemetry-core:1.4.0` | `D1` | `FAILED` vì thiếu sources JAR |
| Lần 2 | `com.acme.platform:telemetry-core:1.4.0` | `D2` | `VALIDATED` sau khi bổ sung sources JAR |

Nếu lần 1 chưa từng được publish, GAV dự kiến vẫn có thể được dùng cho deployment đã sửa sau khi xác nhận version đó chưa có trên Central. Deployment ID của lần 2 vẫn phải được ghi riêng; không thay ID cũ bằng ID mới trong audit record.

**Deployment mới không có nghĩa là luôn phải tăng version.** Nếu release chưa được công khai, việc sửa bundle validation rồi gửi lại thường vẫn thuộc cùng release dự kiến. Nếu version đã được công khai, quy tắc bất biến áp dụng và phải phát hành version mới.

## 3. Xác định deployment đang dừng ở đâu

Trước khi sửa hoặc gửi lại, đọc trạng thái deployment. Portal Publisher API trả về trường `deploymentState`:

| Trạng thái | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| `PENDING` | Upload đã tạo deployment, đang chờ validation service | Chờ xử lý; chưa vội upload lại |
| `VALIDATING` | Portal đang kiểm tra bundle | Chờ kết quả validation |
| `VALIDATED` | Bundle đạt validation, chờ Publish nếu là USER_MANAGED | Review; nếu muốn thay bundle trước publish thì drop deployment cũ rồi tạo deployment mới |
| `PUBLISHING` | Đã bắt đầu publish lên Maven Central | Theo dõi trạng thái đến khi kết thúc; không tạo deployment thay thế một cách vội vàng |
| `PUBLISHED` | Artifact đã được công khai | Không thể sửa nội dung release; phát hành version mới |
| `FAILED` | Validation hoặc quá trình publish gặp lỗi | Đọc `errors` và quyết định sửa bundle, liên hệ hỗ trợ hoặc drop sau khi lưu bằng chứng |

Với API, có thể truy vấn trạng thái bằng deployment ID:

```bash
curl --request POST \
  --header "Authorization: Bearer <PORTAL_TOKEN>" \
  "https://central.sonatype.com/api/v1/publisher/status?id=<DEPLOYMENT_ID>"
```

Response JSON có `deploymentState` và có thể có `errors` khi FAILED. Với giao diện Portal, mở tab **Deployments**, chọn đúng deployment và đọc cột **Validation Results**. [Sonatype — Publisher API](https://central.sonatype.org/publish/publish-portal-api/)

### 3.1. Đừng nhầm upload failure với validation failure

Hai trường hợp cần cách xử lý khác nhau:

- **Upload không tạo deployment:** request bị từ chối trước khi Portal tạo deployment, ví dụ token sai, archive quá lớn, multipart sai hoặc file không giải nén được. Có thể không có deployment ID để truy vấn.
- **Upload thành công nhưng validation thất bại:** Portal đã tạo deployment ID, sau đó đánh dấu FAILED vì nội dung bundle không đáp ứng yêu cầu. Dùng ID đó để đọc lỗi và lưu bằng chứng.

Nếu client timeout sau khi gửi request, chưa thể kết luận Portal không tạo deployment. Hãy kiểm tra Deployments theo tên, thời điểm và GAV trước khi retry để tránh tạo deployment trùng.

### 3.2. FAILED không phải lúc nào cũng là lỗi bundle

`FAILED` có thể xuất hiện do validation hoặc do publish sau khi validation. Đọc `errors`, thời điểm và trạng thái trước đó:

- Lỗi metadata, chữ ký, checksum, tọa độ hoặc archive thường cần sửa local build.
- Lỗi dịch vụ hoặc lỗi xảy ra trong giai đoạn PUBLISHING có thể cần kiểm tra Central Status và liên hệ Central Support.
- Không sửa POM hoặc đổi version một cách tùy tiện nếu lỗi thực tế là sự cố dịch vụ hoặc quyền publisher.

## 4. Đọc Validation Results và xác định file cần sửa

Validation Results là điểm bắt đầu của vòng sửa lỗi. Ghi lại mỗi lỗi theo component, đường dẫn file, rule thất bại và cách sửa dự kiến.

| Nhóm lỗi | Ví dụ biểu hiện | Việc cần kiểm tra |
| --- | --- | --- |
| POM metadata | Thiếu name, description, URL, license, developers hoặc SCM | POM nguồn và effective POM |
| Tọa độ | groupId sai namespace, artifactId/version không nhất quán | GAV trong từng POM và quyền namespace |
| Version | Version kết thúc bằng `-SNAPSHOT` hoặc release đã tồn tại | Chính sách version và lịch sử publish |
| Sources/Javadoc | Thiếu file classifier bắt buộc | Maven Source/Javadoc Plugin và file attach |
| Chữ ký | Thiếu `.asc` hoặc chữ ký không khớp file | GPG key, signing phase và đúng cặp file |
| Checksum | Thiếu `.md5`/`.sha1` hoặc digest sai | Tạo checksum từ file cuối cùng sau build/ký |
| Repository layout | Sai thư mục groupId/artifactId/version hoặc sai tên file | Cấu trúc archive trước upload |
| Parent/dependency metadata | POM tham chiếu parent không resolve được hoặc dependency metadata không đúng | Parent GAV và POM được đóng gói |
| Archive | ZIP hỏng, có thư mục bọc thừa hoặc file ngoài phạm vi | Kiểm tra danh sách file và giải nén thử |

Không nên chỉ đọc thông báo tổng quát “validation failed”. Xác định đúng component và file bị lỗi để tránh sửa nhầm module trong bundle nhiều GAV.

## 5. Quy trình sửa lỗi và dựng lại bundle

Thực hiện vòng sửa lỗi theo thứ tự sau:

1. **Giữ bằng chứng của deployment cũ.** Lưu deployment ID, deployment name, GAV, trạng thái, Validation Results/`errors`, thời điểm upload, Git tag và commit SHA.
2. **Sửa tại nguồn.** Cập nhật POM, cấu hình plugin, source code hoặc quy trình tạo archive trong repository/build workspace.
3. **Chạy lại build và test.** Xác nhận thay đổi không làm hỏng compile, test, package hoặc integration test.
4. **Tạo lại artifact.** Không vá thủ công một file JAR/POM nằm trong ZIP đã upload; tạo lại từ source và cấu hình đã sửa để có thể tái lập.
5. **Tạo lại chữ ký.** Mọi file thay đổi phải được ký lại bằng khóa phát hành phù hợp.
6. **Tạo lại checksum.** Tính digest từ đúng file cuối cùng đã ký/đóng gói.
7. **Tạo bundle mới.** Bảo đảm layout và danh sách file phản ánh cùng một lần build.
8. **Kiểm tra bundle trước upload.** Giải nén thử, kiểm tra POM, classifier, signature và checksum.
9. **Upload thành deployment mới.** Lưu deployment ID mới ngay khi API trả về.
10. **Validation lại.** Chỉ publish deployment mới sau khi đạt yêu cầu.

```mermaid
flowchart TD
    A["Lưu ID và lỗi deployment cũ"] --> B["Sửa POM / source / build config"]
    B --> C["Build + test"]
    C --> D["Tạo artifacts và POM"]
    D --> E["Ký lại các file"]
    E --> F["Tạo checksum mới"]
    F --> G["Đóng gói bundle mới"]
    G --> H["Kiểm tra archive và GAV"]
    H --> I["Upload deployment mới"]
    I --> J["Lưu deployment ID mới"]
    J --> K["Validation"]
```

**Thứ tự ký và checksum rất quan trọng:** sửa một byte trong JAR hoặc POM làm chữ ký và digest cũ không còn khớp. Sau khi thay đổi nội dung, phải tạo lại chữ ký/checksum cho file mới; không sao chép các file sidecar từ bundle cũ.

### 5.1. Ví dụ sửa thiếu sources JAR

Validation Results báo thiếu:

```text
telemetry-core-1.4.0-sources.jar
```

POM khai báo packaging `jar` và artifact chính đã có. Nhóm cần:

- Bật hoặc cấu hình Maven Source Plugin để tạo sources JAR.
- Chạy lại lifecycle release để tạo file classifier `sources`.
- Ký file sources JAR mới.
- Tạo checksum cho file sources JAR mới.
- Đóng gói lại toàn bộ component theo Maven Repository Layout.
- Upload thành deployment mới.

Không đổi tên JAR chính thành `-sources.jar` bằng thao tác rename; sources JAR phải chứa source tương ứng với artifact phát hành.

### 5.2. Ví dụ sửa chữ ký không hợp lệ

Portal báo chữ ký của `telemetry-core-1.4.0.jar` không hợp lệ. Hãy xác định nguyên nhân:

- JAR bị thay đổi sau khi ký.
- File `.asc` thuộc về một bản JAR khác.
- Pipeline ký nhầm thư mục staging hoặc nhầm version.
- Public key/fingerprint không đúng với khóa đã ký.
- Khóa ký hoặc cấu hình GPG không phù hợp yêu cầu Central.

Sau khi sửa pipeline, build lại artifact cuối, ký lại đúng file, tạo checksum mới rồi đóng gói bundle mới. Không chỉ upload lại file `.asc` riêng lẻ hoặc chép chữ ký cũ sang deployment mới.

### 5.3. Ví dụ sửa sai GAV hoặc POM

Nếu groupId, artifactId hoặc version trong POM không khớp thư mục archive, sửa POM và cấu trúc archive đồng bộ. Với project nhiều module, kiểm tra GAV hiệu lực sau kế thừa parent; đừng chỉ thay tọa độ trong tên thư mục ZIP.

Nếu namespace chưa xác minh hoặc user không có quyền publish, lỗi không nằm trong POM. Xác minh namespace và quyền publisher trước khi upload lại; gửi cùng bundle sẽ không giải quyết được lỗi authorization.

## 6. Tạo deployment mới qua Portal UI hoặc API

### 6.1. Portal UI

Sau khi đã tạo ZIP mới:

1. Mở Central Publisher Portal và chọn **Publish Component**.
2. Đặt deployment name mới, có thể thêm hậu tố lần thử hoặc version để dễ nhận diện.
3. Chọn ZIP đã sửa.
4. Bắt đầu upload.
5. Chờ Portal validation và mở Validation Results.
6. Nếu đạt, Publish theo quy trình USER_MANAGED hoặc theo cấu hình automatic.

Portal Guide mô tả rõ rằng sau khi sửa các vấn đề ở local build, publisher gửi lại bằng thao tác Publish Component để tạo deployment mới với ZIP cập nhật. [Sonatype — Component Validation](https://central.sonatype.org/publish/publish-portal-guide/)

### 6.2. Portal Publisher API

Upload bundle mới qua endpoint upload:

```bash
curl --request POST \
  --header "Authorization: Bearer <PORTAL_TOKEN>" \
  --form "bundle=@central-bundle-fixed.zip;type=application/octet-stream" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=telemetry-core-1.4.0-fix-1&publishingType=USER_MANAGED"
```

Nếu upload thành công, API trả HTTP `201 Created` và body `text/plain` là UUID của deployment mới. Ví dụ:

```text
HTTP/2 201
Content-Type: text/plain;charset=UTF-8

<NEW_DEPLOYMENT_UUID>
```

Lưu UUID này thành `deploymentId` của lần sửa. Không tái sử dụng ID của deployment FAILED cũ; ID cũ vẫn dùng để xem lịch sử và lỗi cũ.

Truy vấn trạng thái deployment mới:

```bash
curl --request POST \
  --header "Authorization: Bearer <PORTAL_TOKEN>" \
  "https://central.sonatype.com/api/v1/publisher/status?id=<NEW_DEPLOYMENT_UUID>"
```

Đọc `deploymentState` và `errors`. Khi deployment đạt `VALIDATED` và dùng `USER_MANAGED`, người có quyền có thể Publish bằng Portal UI hoặc API. Nếu chọn `AUTOMATIC`, Portal tự publish sau validation đạt. [Sonatype — Publisher API](https://central.sonatype.org/publish/publish-portal-api/)

## 7. Quản lý deployment cũ sau khi sửa

Deployment cũ có giá trị truy vết. Không xóa nó ngay chỉ vì đã có deployment mới.

| Trạng thái deployment cũ | Cách xử lý |
| --- | --- |
| `FAILED` do lỗi bundle | Giữ ID và lỗi trong release record; nếu cần Sonatype hỗ trợ thì không drop |
| `FAILED` và không cần điều tra/hỗ trợ | Có thể drop sau khi đã lưu bằng chứng |
| `VALIDATED` nhưng quyết định thay bundle trước khi publish | Không publish bundle cũ; có thể drop rồi tạo deployment mới |
| `PUBLISHING` | Theo dõi đến trạng thái cuối; không tạo bản thay thế khi chưa biết kết quả |
| `PUBLISHED` | Không thể drop hoặc sửa artifact đã công khai |

Publisher API cho phép DELETE deployment ở trạng thái `VALIDATED` hoặc `FAILED`. Tuy nhiên, Sonatype yêu cầu không drop deployment FAILED nếu đang gửi yêu cầu hỗ trợ, vì file của deployment có thể cần cho việc điều tra. Không dùng DELETE để xóa component đã PUBLISHED. [Sonatype — Publish or Drop a Deployment](https://central.sonatype.org/publish/publish-portal-api/)

### 7.1. Lưu lịch sử deployment

Một release có thể có nhiều lần thử:

| Trường | Lần thử 1 | Lần thử 2 |
| --- | --- | --- |
| Deployment ID | `D1` | `D2` |
| Bundle checksum | `SHA256-A` | `SHA256-B` |
| Commit SHA | `commit-A` | `commit-B` |
| GAV | `com.acme.platform:telemetry-core:1.4.0` | `com.acme.platform:telemetry-core:1.4.0` |
| Kết quả | `FAILED` | `PUBLISHED` |
| Lý do | Thiếu sources JAR | Đã bổ sung sources và ký lại |

Ví dụ cho thấy một GAV dự kiến có thể trải qua nhiều deployment trước khi công khai. Mỗi ID gắn với một bundle và kết quả riêng. Giữ record cũ để audit, tránh ghi đè ID cũ bằng ID mới.

Central Publisher Portal tự dọn các deployment hiển thị trên tab Deployments sau 90 ngày. Vì vậy, lưu deployment ID, GAV, checksum bundle, Git tag, commit SHA và lỗi vào hệ thống release record của tổ chức; không phụ thuộc vào việc lịch sử Portal sẽ tồn tại mãi. [Sonatype — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/)

## 8. Khi nào giữ nguyên version, khi nào phải tăng version?

Đây là quyết định quan trọng nhất trong vòng sửa lỗi:

| Tình huống | GAV/version | Hành động |
| --- | --- | --- |
| Upload bị từ chối trước khi tạo deployment | Version dự kiến chưa được publish | Sửa request/bundle và upload lại; kiểm tra Portal trước nếu kết quả request không rõ |
| Deployment FAILED ở validation, chưa từng publish | Thường giữ version release dự kiến nếu GAV chưa tồn tại công khai | Sửa bundle và tạo deployment mới |
| Deployment VALIDATED nhưng chưa publish, phát hiện cần sửa | GAV chưa công khai | Drop deployment cũ nếu phù hợp, sửa bundle và tạo deployment mới |
| Deployment đang PUBLISHING | Chưa biết kết quả cuối | Theo dõi ID hiện tại; không retry hoặc đổi version theo phỏng đoán |
| Artifact đã PUBLISHED và phát hiện lỗi | Bắt buộc dùng version mới | Sửa source và phát hành release mới |
| GAV/version đã tồn tại trên Central | Không được ghi đè | Chọn version mới theo chính sách dự án |

Ví dụ dùng Semantic Versioning:

```text
1.4.0  -> release đã công khai, phát hiện lỗi
1.4.1  -> bản sửa lỗi tương thích ngược (patch release)
```

Nếu thay đổi không tương thích ngược, chọn version MAJOR mới theo chính sách SemVer. Maven Central không cho sửa hoặc xóa nội dung đã publish, kể cả khi phát hiện lỗi chỉ vài phút sau release. [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/)

### 8.1. Vì sao không được ghi đè artifact đã publish?

Build tool và người dùng có thể cache một release theo GAV. Nếu cùng một version trả về nội dung khác nhau theo thời điểm, hai máy build cùng dependency có thể nhận byte khác nhau và tạo ra kết quả không thể tái lập.

Chữ ký và checksum cũng mất ý nghĩa nếu artifact có thể thay đổi dưới cùng một version. Vì vậy, Central duy trì tính bất biến: một version đã công khai phải luôn đại diện cho cùng nội dung. Khi cần sửa, phát hành version mới và thông báo cho consumer.

## 9. Phân biệt lỗi validation với lỗi đã publish

Không phải mọi lỗi đều nên giải quyết bằng cách upload bundle mới ngay lập tức.

### 9.1. Validation FAILED

Dấu hiệu:

- Deployment chưa đạt `VALIDATED`.
- Validation Results nêu component hoặc file vi phạm.
- GAV chưa được công khai từ deployment này.

Hướng xử lý: sửa local build, tạo bundle mới, upload deployment mới, lưu ID mới và validation lại.

### 9.2. Publish FAILED sau khi validation đạt

Dấu hiệu:

- Deployment từng đạt `VALIDATED`.
- Portal/API đã chuyển sang `PUBLISHING`.
- Sau đó trạng thái thành `FAILED`.

Hướng xử lý:

1. Lưu deployment ID và trường `errors`.
2. Kiểm tra Central Status để xác định có sự cố dịch vụ không.
3. Không drop deployment nếu cần Sonatype điều tra.
4. Không gửi lại bundle mù quáng khi chưa rõ trạng thái component trên Central.
5. Nếu Sonatype xác nhận cần một deployment khác, tạo bundle/deployment theo hướng dẫn hỗ trợ.

### 9.3. Artifact đã PUBLISHED nhưng consumer chưa resolve được

Đây có thể là độ trễ đồng bộ, cache hoặc sai GAV/URL. Trước khi phát hành version mới:

- Xác nhận status deployment là `PUBLISHED`.
- Kiểm tra POM và artifact theo Maven Repository Layout.
- Dùng URL repository trực tiếp hoặc PURL để đối chiếu.
- Thử từ một local repository cache sạch.
- Đọc lỗi consumer để phân biệt 404, sai tọa độ và lỗi metadata.

Nếu artifact thực sự đã công khai và nội dung có lỗi, không tạo lại cùng version. Phát hành version mới.

## 10. Thiết kế vòng lặp sửa lỗi trong CI/CD

Pipeline cần lưu trạng thái và bằng chứng để có thể tiếp tục sau lỗi. Một mô hình hữu ích:

```mermaid
flowchart TD
    A["Release tag và commit đã duyệt"] --> B["Build + test"]
    B --> C["Đóng gói, ký, checksum"]
    C --> D["Kiểm tra bundle"]
    D --> E["Upload"]
    E --> F["Lưu deployment ID"]
    F --> G["Poll status"]
    G --> H{"State"}
    H -->|"PENDING / VALIDATING"| G
    H -->|"VALIDATED"| I["Review / Publish"]
    I --> J["Theo dõi PUBLISHING"]
    J --> K["PUBLISHED"]
    H -->|"FAILED"| L["Lưu errors và artifacts"]
    L --> M["Tạo issue hoặc sửa build"]
    M --> N["Tạo bundle mới"]
    N --> O["Upload deployment ID mới"]
    O --> G
```

Một release record tối thiểu nên lưu:

- GAV của từng component.
- Git tag và commit SHA.
- Bundle checksum.
- Deployment ID cho từng lần upload.
- Deployment name và publishing type.
- Validation Results hoặc errors.
- Người/nhóm phê duyệt publish.
- Trạng thái cuối cùng và thời điểm publish.

Không lưu Portal token, private key hoặc passphrase trong release record.

### 10.1. Tránh retry mù quáng

Nếu request upload bị timeout, client có thể không nhận được deployment ID dù server đã tạo deployment. Trước khi upload lại:

1. Kiểm tra Deployments trong Portal theo tên và thời điểm.
2. Đối chiếu GAV, checksum bundle và trạng thái.
3. Nếu tìm thấy deployment, tiếp tục bằng ID đó.
4. Nếu không xác định được request trước đã tạo deployment hay chưa, thu thập log và liên hệ hỗ trợ khi cần.
5. Chỉ gửi request mới khi đã biết lần trước chưa tạo deployment hoặc đã quyết định tạo deployment mới có chủ đích.

Đây là cách tránh nhiều deployment không cần thiết và tránh nhầm lẫn giữa ID của bundle cũ với bundle đã sửa.

## 11. Bài thực hành: sửa một deployment bị thiếu chữ ký

**Bối cảnh:** Acme phát hành `com.acme.platform:telemetry-core:1.4.0`. Deployment `D1` chuyển sang `FAILED`. Validation Results ghi nhận chữ ký của JAR không hợp lệ.

**Yêu cầu:**

1. Lưu deployment ID `D1`, lỗi validation, GAV, Git tag, commit SHA và checksum bundle.
2. Kiểm tra JAR có bị thay sau khi ký hoặc chữ ký có thuộc file/version khác không.
3. Sửa pipeline để ký đúng artifact cuối cùng.
4. Build lại JAR và sources/Javadoc nếu có thay đổi liên quan.
5. Tạo lại chữ ký và checksum cho các file đã thay đổi.
6. Đóng gói ZIP mới theo Maven Repository Layout và kiểm tra archive.
7. Upload bằng Portal UI hoặc API.
8. Lưu deployment ID mới `D2`.
9. Truy vấn trạng thái `D2` đến khi VALIDATED hoặc FAILED.
10. Nếu VALIDATED, thực hiện publish theo quy trình của nhóm.
11. Sau PUBLISHED, tải artifact từ Central và xác minh chữ ký/checksum bằng consumer độc lập.
12. Giữ record của D1 để audit; chỉ drop D1 khi không cần Sonatype hỗ trợ điều tra.

### Câu hỏi đánh giá

1. Vì sao không thể sửa file JAR bên trong deployment D1?
2. Khi upload bundle mới, vì sao phải lưu deployment ID D2?
3. Nếu D1 FAILED ở validation và chưa từng publish, có nhất thiết phải tăng version không?
4. Nếu D1 đã PUBLISHED, có thể upload lại cùng GAV/version với chữ ký mới không?
5. Vì sao phải tạo lại checksum và chữ ký sau khi sửa artifact?
6. Khi nào có thể drop deployment FAILED?
7. Khi nào không nên drop deployment FAILED?
8. Nếu deployment đang PUBLISHING, vì sao không nên upload lại ngay?
9. Nếu request upload timeout nhưng không có response UUID, cần kiểm tra gì?
10. Nếu consumer vẫn không resolve sau PUBLISHED, nên kiểm tra gì trước khi tạo version mới?

**Đáp án gợi ý:**

| Câu | Đáp án |
| --- | --- |
| 1 | Deployment là bản ghi của bundle đã upload; sửa source và tạo bundle mới sẽ tạo deployment khác. |
| 2 | Mỗi lần upload có deployment ID riêng; ID dùng để truy vấn trạng thái và truy vết bundle. |
| 3 | Không nhất thiết. Nếu version chưa từng công khai và GAV chưa tồn tại trên Central, có thể giữ version dự kiến khi gửi bundle đã sửa. |
| 4 | Không. Component đã PUBLISHED là bất biến; phải phát hành version mới. |
| 5 | Digest và chữ ký gắn với byte của file; nội dung đổi thì sidecar cũ không còn khớp. |
| 6 | Khi đã lưu bằng chứng và không cần giữ deployment để điều tra/hỗ trợ. |
| 7 | Khi đang yêu cầu Sonatype hỗ trợ, vì file deployment có thể cần cho điều tra. |
| 8 | Vì chưa biết kết quả cuối; upload lại có thể tạo deployment trùng hoặc gây nhầm lẫn. |
| 9 | Kiểm tra Portal theo deployment name/thời điểm/GAV và log trước khi retry. |
| 10 | Kiểm tra GAV, repository URL, POM, trạng thái Central, cache và lỗi resolve cụ thể. |

## 12. Checklist trước khi gửi deployment mới

- [ ] Đã lưu ID, trạng thái và Validation Results của deployment cũ.
- [ ] Đã xác định lỗi thuộc upload, validation hay publish.
- [ ] Đã sửa tại source/POM/build configuration.
- [ ] Đã build và test lại từ source.
- [ ] Đã tạo lại artifact bị ảnh hưởng.
- [ ] Đã ký lại các file thay đổi.
- [ ] Đã tạo lại checksum cho đúng byte của file cuối.
- [ ] Đã kiểm tra POM, GAV, classifier và Maven Repository Layout.
- [ ] Đã giải nén thử bundle và loại bỏ file tạm/không liên quan.
- [ ] Đã xác nhận GAV chưa được công khai trước khi giữ nguyên version.
- [ ] Đã upload thành deployment mới và lưu ID mới.
- [ ] Đã kiểm tra trạng thái deployment mới trước khi publish.
- [ ] Đã giữ deployment FAILED cũ nếu cần hỗ trợ điều tra.
- [ ] Nếu artifact đã PUBLISHED, đã chọn version mới thay vì ghi đè.

## 13. Tài liệu tham khảo chính thức

- [Sonatype — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): validation results, gửi lại ZIP cập nhật bằng một deployment mới và chính sách bất biến sau publish.
- [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/): deployment states, trường errors, truy vấn status, publish và drop deployment.
- [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): không thể sửa/xóa component đã công khai; cách khắc phục là phát hành version mới.
- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/): POM, tọa độ, sources/Javadoc, checksum và chữ ký.
- [Sonatype — Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): cấu trúc và yêu cầu archive trước khi upload.
- [Sonatype — 403 Updating Artifact FAQ](https://central.sonatype.org/faq/403-error/): lỗi khi cố cập nhật artifact đã tồn tại và cách phân biệt với lỗi quyền khác.

Ví dụ GAV, deployment ID và thông báo validation trong bài là giả định. Khi xử lý release thật, dựa trên Validation Results/`errors` của deployment cụ thể, giữ lại bằng chứng và đối chiếu tài liệu Sonatype trước khi drop hoặc gửi lại bundle.
