# Phân biệt trang tìm kiếm, địa chỉ tải artifact và API xuất bản

Một thư viện JVM có thể xuất hiện trên giao diện Maven Central, được Maven hoặc Gradle tải bằng URL tới tệp JAR/POM, và được nhà phát triển đưa lên Central qua một API xuất bản. Ba thao tác này liên quan đến cùng một artifact nhưng phục vụ ba nhu cầu khác nhau: **tra cứu thông tin**, **tiêu thụ tệp đã phát hành** và **đăng một bản phát hành mới**.

Sự khác biệt này đặc biệt quan trọng khi xây dựng CI/CD: một kết quả tìm kiếm không phải đường dẫn tải JAR; một URL tải tệp không phải API nhận bản phát hành; và gửi bundle thành công tới API chưa chắc artifact đã công khai.

## 1. Nhận diện nhanh theo mục đích

| Thành phần | Địa chỉ minh họa | Người dùng chính | Thao tác | Kết quả |
| --- | --- | --- | --- | --- |
| **Trang tìm kiếm (Search UI)** | [https://central.sonatype.com/](https://central.sonatype.com/) | Lập trình viên đọc bằng trình duyệt | Nhập tên, GAV hoặc từ khóa | Danh sách artifact, phiên bản, metadata |
| **API tìm kiếm (Search REST API)** | `https://search.maven.org/solrsearch/select` | Script, công cụ tra cứu tự động | `GET` với tham số `q`, `rows`, `wt` | Kết quả tìm kiếm dạng JSON/XML |
| **Repository tải artifact (download repository)** | `https://repo.maven.apache.org/maven2/` hoặc `https://repo1.maven.org/maven2/` | Maven, Gradle, CI, repository proxy | `GET`/`HEAD` tới đường dẫn tệp | Byte của `.pom`, `.jar`, checksum, metadata... |
| **API xuất bản (Portal Publisher API)** | `https://central.sonatype.com/api/v1/publisher/...` | Plugin xuất bản, publisher, CI release | API có xác thực; các thao tác `POST`, đôi khi `DELETE` | Deployment được tải lên, xác thực, phát hành hoặc hủy |

**Lưu ý về tên miền:** `central.sonatype.com` vừa có giao diện tra cứu cho con người vừa cung cấp những đường dẫn API phát hành. Không thể xác định tính năng chỉ từ hostname; cần xem **path, HTTP method, kiểu dữ liệu và quyền truy cập**.

Maven Central có nhiều hệ thống hỗ trợ nhưng không phải chúng dùng chung một endpoint. Chẳng hạn, dịch vụ tìm kiếm trả JSON về artifact, trong khi CDN của Central phục vụ các tệp nhị phân và metadata theo cấu trúc thư mục Maven.

## 2. GAV là cầu nối giữa tra cứu và tải xuống

Artifact Maven thường được nhận diện bằng **GAV**:

- **`groupId`**: nhóm hoặc namespace, ví dụ `org.apache.commons`.
- **`artifactId`**: tên module, ví dụ `commons-lang3`.
- **`version`**: phiên bản, ví dụ `3.14.0`.

Tọa độ đầy đủ được viết:

```text
org.apache.commons:commons-lang3:3.14.0
```

Đây là ví dụ minh họa quy tắc địa chỉ. Để tạo đường dẫn tệp kiểu Maven repository, chuyển dấu chấm trong `groupId` thành dấu gạch chéo, rồi thêm `artifactId/version/filename`:

```text
GAV:
  org.apache.commons : commons-lang3 : 3.14.0

Đường dẫn tương đối:
  org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar

Địa chỉ tải:
  https://repo.maven.apache.org/maven2/
  org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar
```

Hai dòng cuối phải **ghép liên tục** thành một URL khi sử dụng. POM tương ứng có tên `commons-lang3-3.14.0.pom` tại cùng thư mục.

Đường dẫn này chỉ mô tả vị trí dự kiến của một file trong repository. Với các artifact có packaging khác, classifier như `sources`/`javadoc` hoặc kiểu file khác, tên tệp sẽ thay đổi. Tọa độ GAV không tự bảo đảm một phiên bản đã được xuất bản hoặc đã có sẵn trên CDN.

## 3. Trang tìm kiếm: nơi khám phá và kiểm tra thông tin

Tại [Central Search](https://central.sonatype.com/), người đọc có thể tìm bằng từ khóa, nhóm, tên artifact hoặc duyệt phiên bản. Giao diện thích hợp để:

1. Tìm **GAV chính xác** trước khi đưa dependency vào dự án.
2. Xem các **phiên bản** và metadata mà Central hiển thị.
3. Kiểm tra xem một thư viện dự kiến phát hành đã xuất hiện trong **chỉ mục tìm kiếm** hay chưa.
4. Lấy đoạn cấu hình Maven/Gradle để dùng trong `pom.xml` hoặc `build.gradle.kts`.

Trang kết quả không phải nguồn tệp JAR để khai báo nguyên trạng trong `repositories`. Ví dụ `https://central.sonatype.com/artifact/...` là trang thông tin cho người xem, không phải URL gốc của một Maven repository.

`search.maven.org` là địa chỉ gắn với giao diện tìm kiếm cũ; Sonatype đã chuyển hướng trải nghiệm trình duyệt về `central.sonatype.com`. API tra cứu `search.maven.org/solrsearch/select` là dịch vụ riêng cho các công cụ đang dùng giao thức đó. Khi viết tài liệu hoặc hướng dẫn tìm bằng trình duyệt, ưu tiên đường dẫn Central Search hiện hành.

**Giới hạn của tìm kiếm:** Kết quả phụ thuộc vào chỉ mục tìm kiếm. Một artifact có thể được phát hành và truy cập bằng repository download trước khi nó xuất hiện trong kết quả tìm kiếm. Vì vậy, không nên kết luận “chưa phát hành” chỉ từ một lần tìm không thấy.

## 4. Search REST API: để hỏi thông tin bằng script

API tìm kiếm không đòi hỏi bạn phải điền đường dẫn tệp theo tọa độ GAV. Thay vào đó, client gửi một **truy vấn**, dịch vụ trả về các kết quả phù hợp.

Ví dụ với `curl`, mã hóa truy vấn qua tham số:

```bash
curl --fail --silent --show-error --get \
  'https://search.maven.org/solrsearch/select' \
  --data-urlencode 'q=g:"org.apache.commons" AND a:"commons-lang3"' \
  --data-urlencode 'rows=10' \
  --data-urlencode 'wt=json'
```

Ý nghĩa:

| Tham số | Ví dụ | Tác dụng |
| --- | --- | --- |
| `q` | `g:"org.apache.commons" AND a:"commons-lang3"` | Tìm đúng group và artifact |
| `rows` | `10` | Giới hạn số kết quả |
| `wt` | `json` | Nhận JSON để script xử lý |

Kết quả JSON chứa thông tin tìm kiếm và các phần tử kết quả, thường trong `response.docs`. Đây là **metadata tra cứu**, không phải nội dung của `commons-lang3-3.14.0.jar`. API này dùng để chọn hoặc xác minh tọa độ; để nhận artifact, build tool vẫn phải truy cập repository download.

Không đặt token phát hành trong yêu cầu tìm kiếm công khai. Search REST API và Portal Publisher API có nhiệm vụ cũng như cơ chế xác thực khác nhau.

## 5. Địa chỉ tải artifact: nguồn mà Maven và Gradle tiêu thụ

Maven Central phục vụ nội dung repository bằng các endpoint HTTPS:

```text
https://repo.maven.apache.org/maven2/
https://repo1.maven.org/maven2/
```

Ví dụ tải POM và kiểm tra phản hồi HTTP của một phiên bản:

```bash
# Chỉ lấy header để kiểm tra tệp có truy cập được hay không
curl --head --fail --location \
  'https://repo.maven.apache.org/maven2/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom'

# Lấy POM thực tế
curl --fail --location --output commons-lang3-3.14.0.pom \
  'https://repo.maven.apache.org/maven2/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom'
```

`GET` trả nội dung file, còn `HEAD` chỉ trả header (nếu endpoint hỗ trợ). Với URL sai hoặc tệp chưa có, có thể nhận `404`; lỗi mạng, mirror/proxy hoặc quyền truy cập cũng cần được kiểm tra trước khi kết luận artifact chưa tồn tại.

Thông thường không cần tải JAR bằng tay: build tool chọn file, đọc POM, phân giải dependencies bắc cầu và lưu cache.

**Maven**, khai báo artifact trong `pom.xml`:

```xml
<dependencies>
  <dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
  </dependency>
</dependencies>
```

Với cấu hình Maven thông dụng, repository Central đã được biết qua Super POM và có thể được thay bằng mirror trong `settings.xml`.

**Gradle**, khai báo trong `build.gradle.kts`:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

`mavenCentral()` hướng tới nguồn Maven Central phục vụ artifact; nó không truy vấn trang HTML để “cào” link và không gửi bundle phát hành lên Portal API.

Trong tổ chức, Maven hoặc Gradle có thể tải gián tiếp qua Nexus/Artifactory proxy. Khi đó URL repository cấu hình là endpoint nội bộ, còn dữ liệu upstream vẫn có thể xuất phát từ Central.

## 6. API xuất bản: gửi một phiên bản mới vào quy trình phát hành

Một nhà phát hành muốn công bố thư viện JVM có namespace hợp lệ, POM và các artifact đã chuẩn bị phải dùng quy trình xuất bản của Maven Central. API phù hợp cho tích hợp riêng và một số công cụ CI là **Central Portal Publisher API**:

```text
https://central.sonatype.com/api/v1/publisher/
```

Khác với repository download, API này **yêu cầu xác thực và quyền xuất bản namespace**. Tài khoản publisher tạo user token; theo tài liệu API, header `Authorization: Bearer ...` chứa giá trị **Base64 của cặp user-token username:password**. Base64 chỉ là encoding, không mã hóa bí mật: hãy lưu token và giá trị Bearer trong secret manager của CI, không đưa vào repository hoặc log.

Một deployment bắt đầu từ **bundle** được đóng gói theo cấu trúc Maven repository với POM, artifact và những tệp/chữ ký cần thiết. Tạo bundle là bước riêng; việc upload một ZIP bất kỳ không bảo đảm vượt qua kiểm tra của Central.

### Bước 1: upload deployment bundle

Giả sử CI đã tạo `central-bundle.zip` hợp lệ và biến môi trường `CENTRAL_BEARER` đã chứa giá trị token Base64:

```bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer ${CENTRAL_BEARER}" \
  --form 'bundle=@central-bundle.zip;type=application/octet-stream' \
  'https://central.sonatype.com/api/v1/publisher/upload?publishingType=USER_MANAGED'
```

Endpoint nhận `multipart/form-data` với part tên `bundle`. Với upload thành công, response trả về một **deployment ID** (thường là chuỗi UUID), không phải nội dung JAR và cũng chưa phải bằng chứng artifact đã xuất hiện trên Central.

Tham số `publishingType`:

- `USER_MANAGED`: sau khi validation đạt, publisher chủ động thực hiện thao tác phát hành; đây là giá trị mặc định.
- `AUTOMATIC`: sau validation đạt, hệ thống tự chuyển tới bước phát hành.

### Bước 2: hỏi trạng thái deployment

Dùng deployment ID trả về từ bước upload (giả sử lưu trong `DEPLOYMENT_ID`):

```bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer ${CENTRAL_BEARER}" \
  "https://central.sonatype.com/api/v1/publisher/status?id=${DEPLOYMENT_ID}"
```

**Chú ý method:** endpoint trạng thái trong tài liệu Portal Publisher API sử dụng `POST` dù thao tác có tính chất tra cứu. Không tự suy từ tên `status` rằng phải dùng `GET`.

Một phản hồi có thể chứa `deploymentId`, `deploymentState`, `deploymentName` và các package URL (`purls`) khi phù hợp. Các trạng thái có ý nghĩa:

| `deploymentState` | Ý nghĩa | Hành động tiếp theo |
| --- | --- | --- |
| `PENDING` | Đã nhận deployment, đang chờ xử lý | Tiếp tục theo dõi |
| `VALIDATING` | Hệ thống đang xác thực nội dung | Tiếp tục theo dõi |
| `VALIDATED` | Bundle hợp lệ, đang đợi publisher nếu dùng `USER_MANAGED` | Quyết định phát hành hoặc hủy |
| `PUBLISHING` | Hệ thống đang chuyển artifact vào Maven Central | Theo dõi đến kết quả cuối |
| `PUBLISHED` | Đã xuất bản thành công theo trạng thái của Portal | Chuyển sang bước kiểm tra khả năng tải |
| `FAILED` | Validation hoặc xử lý gặp lỗi | Xem chi tiết lỗi và sửa bundle/quy trình |

### Bước 3: phát hành deployment đã validation đạt

Với `publishingType=USER_MANAGED` và trạng thái `VALIDATED`, nhà phát hành có thể bấm **Publish** trong Portal hoặc gọi:

```bash
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer ${CENTRAL_BEARER}" \
  "https://central.sonatype.com/api/v1/publisher/deployment/${DEPLOYMENT_ID}"
```

Lệnh này yêu cầu chuyển sang phát hành; cần tiếp tục xem `status` tới `PUBLISHED`. Không coi mã HTTP thành công của lệnh publish là bằng chứng artifact đã truy cập được từ mọi vùng CDN.

**Trong CI/CD thực tế**, ưu tiên công cụ/plugin hỗ trợ Maven Central và quản lý bí mật, ký artifact, bundle cùng lifecycle phát hành. Ví dụ gọi `curl` ở đây giúp hiểu hợp đồng HTTP; các bước chuẩn bị POM, kiểm tra namespace và ký artifact vẫn phải thực hiện riêng.

## 7. Luồng dữ liệu hoàn chỉnh

```mermaid
flowchart TD
    D["Người dùng tra cứu GAV"] --> S["Central Search UI / Search REST API"]
    S --> G["Chọn groupId:artifactId:version"]
    G --> M["Maven / Gradle resolve dependency"]
    M --> R["Central download repository / proxy"]
    R --> F["POM, JAR, metadata, chữ ký"]

    B["Publisher tạo artifact + POM + chữ ký"] --> Z["Đóng gói deployment bundle"]
    Z --> U["POST Portal Publisher API: upload"]
    U --> V["Validation"]
    V -->|"hợp lệ"| P["Publish (tự động hoặc chủ động)"]
    V -->|"không hợp lệ"| E["FAILED: xem lỗi, sửa, upload lại"]
    P --> C["PUBLISHED tại Maven Central"]
    C --> R
```

Mũi tên từ `PUBLISHED` tới repository download thể hiện mục tiêu cuối của xuất bản: consumer phải tải được artifact. Search UI có thể cập nhật chỉ mục theo lịch khác với thời điểm tệp trở nên khả dụng trên repository.

Các chức năng cần được kiểm chứng bằng **quan sát khác nhau**:

| Câu hỏi | Nơi kiểm tra | Dấu hiệu mong đợi |
| --- | --- | --- |
| “Tôi tìm được thư viện nào, có phiên bản nào?” | Central Search UI hoặc Search REST API | Có kết quả và metadata đúng GAV |
| “Consumer có tải được bản 1.2.3 không?” | Download repository hoặc Maven/Gradle sạch | Đúng tệp POM/JAR được tải thành công |
| “Central đã nhận và kiểm tra gói phát hành chưa?” | Portal Publisher API: `upload` và `status` | Có deployment ID, `VALIDATED` hoặc trạng thái tương ứng |
| “Bản phát hành đã hoàn tất chưa?” | Portal Publisher API: `status` | `PUBLISHED` |
| “Người khác có thực sự sử dụng được bản mới không?” | Repository download và dự án Maven/Gradle mới | Resolve đúng GAV, tải thành công, metadata hợp lệ |

## 8. Ví dụ CI/CD: kiểm chứng sau phát hành

Giả sử một nhóm phát triển công bố:

```text
groupId:    io.example.libs
artifactId: sample-client
version:    1.2.3
```

*Đây chỉ là tọa độ giả định, không khẳng định artifact tồn tại.* Sau khi bundle được upload và Portal báo `PUBLISHED`, có thể kiểm tra URL dự kiến:

```text
https://repo.maven.apache.org/maven2/io/example/libs/sample-client/1.2.3/sample-client-1.2.3.pom
https://repo.maven.apache.org/maven2/io/example/libs/sample-client/1.2.3/sample-client-1.2.3.jar
```

Một bản phát hành không nhất thiết dùng `.jar` làm artifact chính (ví dụ packaging `pom` hoặc artifact có classifier); quy trình kiểm tra phải căn cứ đúng nội dung đã publish.

Pipeline nên kiểm chứng theo trình tự:

1. **Trước phát hành:** xác nhận namespace, GAV, POM, license, nguồn/bản tài liệu và chữ ký theo yêu cầu Central; phát hành từ commit/tag xác định.
2. **Upload:** gửi bundle bằng công cụ tích hợp Portal, lưu deployment ID vào log/artifact điều phối (không ghi token).
3. **Validation và publish:** xử lý lỗi nếu `FAILED`; với `USER_MANAGED`, chỉ phát hành khi trạng thái `VALIDATED` và quyết định phát hành đã được cho phép.
4. **Sau publish:** đợi `PUBLISHED`, kiểm tra file trên download repository và chạy thử một dự án consumer trong môi trường sạch.
5. **Tra cứu:** tìm GAV trên Central Search để người dùng dễ khám phá. Việc xuất hiện chậm trên giao diện có thể do chỉ mục chưa cập nhật.

Ví dụ kiểm tra POM trên một repository HTTPS, với tọa độ đã được thay bằng release thực tế:

```bash
curl --head --fail --location \
  'https://repo.maven.apache.org/maven2/io/example/libs/sample-client/1.2.3/sample-client-1.2.3.pom'
```

Nếu cần kiểm tra dependency resolution, dùng một dự án tiêu thụ tối giản trong môi trường CI không có artifact cài sẵn ở Maven local; cách này phát hiện các trường hợp build chỉ chạy được trên máy của publisher.

## 9. Các nhầm lẫn thường gặp

| Hiện tượng | Cách hiểu sai | Cách xử lý đúng |
| --- | --- | --- |
| Dán URL trang `central.sonatype.com/artifact/...` vào `<repository><url>` | Tưởng trang HTML là root Maven repository | Dùng `mavenCentral()`, Central mặc định hoặc URL repository Maven hợp lệ |
| Mở một đường dẫn `/maven2/...jar` trong trình duyệt và nghĩ đó là API upload | Nhầm download endpoint với publishing endpoint | `/maven2/` phục vụ file; upload qua Portal Publisher API có xác thực |
| Gọi `GET` tới `/api/v1/publisher/status` và bị lỗi | Suy đoán method từ tên endpoint | Dùng `POST` theo hợp đồng API |
| Upload bundle trả deployment ID nhưng tìm Central chưa thấy | Đồng nhất “đã nhận upload” với “đã phát hành” | Hỏi `deploymentState`; xử lý `VALIDATED`, `FAILED` hoặc chờ `PUBLISHED` |
| Portal báo `PUBLISHED`, search API chưa có kết quả | Coi kết quả search là trạng thái chính của CDN | Kiểm tra GAV trên download repository; đợi search index cập nhật |
| Dependency resolve trên laptop nhưng không có ở Central | JAR có thể chỉ nằm trong `~/.m2/repository` hoặc kho nội bộ | Kiểm tra repository thực sự cấp tệp, thử runner sạch |
| Download từ Central trả 404 | GAV sai, file không có, nhầm classifier/packaging hoặc chưa khả dụng | Kiểm tra path, POM/packaging và deployment status |
| API publish trả 401/403 | Token không hợp lệ hoặc tài khoản thiếu quyền namespace | Kiểm tra secret, user token, namespace được xác minh và phân quyền |
| Script giải mã Base64 token rồi commit vào Git | Hiểu nhầm Base64 là mã hóa bảo mật | Giữ token trong CI secret store, giới hạn quyền, tránh in header trong log |

Không sử dụng URL tải artifact để `PUT` hoặc `POST` một JAR lên Central. Cũng không dùng API tìm kiếm như nơi nhận bundle: mỗi dịch vụ có hợp đồng HTTP và quy trình riêng.

## 10. Tình huống thực hành có đáp án

**Tình huống A.** Bạn muốn thêm `org.apache.commons:commons-lang3:3.14.0` vào ứng dụng Gradle. Đồng nghiệp gửi link tới Central Search. Bạn sẽ cấu hình dependency như thế nào?

**Đáp án:** Dùng link tìm kiếm để xác nhận GAV, cấu hình `repositories { mavenCentral() }` và `implementation("org.apache.commons:commons-lang3:3.14.0")`. Gradle sẽ resolve POM/JAR từ Maven repository và cache theo quy tắc riêng, không gọi trang HTML như một dependency endpoint.

**Tình huống B.** CI đăng release và API upload trả HTTP thành công kèm deployment ID. Có thể công bố ngay với người dùng rằng bản này đã phát hành chưa?

**Đáp án:** Chưa. Cần kiểm tra `deploymentState`. Với `USER_MANAGED`, sau `VALIDATED` còn phải yêu cầu publish; chỉ khi Portal báo `PUBLISHED` và kiểm tra khả năng tải/resolve thành công mới có đủ cơ sở xác nhận bản release sẵn sàng cho người tiêu dùng.

**Tình huống C.** Portal đã báo `PUBLISHED` nhưng UI tìm kiếm chưa có phiên bản mới. Trong hai địa chỉ `central.sonatype.com` và `repo.maven.apache.org/maven2`, bạn nên kiểm tra đâu để biết dependency có tải được chưa?

**Đáp án:** Kiểm tra đường dẫn POM/JAR tại repository download và thực hiện resolution từ dự án Maven/Gradle sạch. Search UI kiểm tra khả năng khám phá, nhưng chỉ mục có thể cập nhật trễ.

**Tình huống D.** Một công cụ nội bộ dùng `GET https://search.maven.org/solrsearch/select?...` để tìm GAV. Người viết công cụ muốn thêm bearer token và đổi URL thành `/api/v1/publisher/upload` để tìm chính xác hơn. Đề xuất đó đúng không?

**Đáp án:** Không. Search REST API phục vụ tra cứu; Publisher API dùng để gửi bundle phát hành, đòi quyền publish và trả deployment ID. Chuyển endpoint không làm kết quả tìm kiếm chính xác hơn, mà làm sai chức năng và lộ bí mật không cần thiết.

## 11. Nguồn tham khảo chính thức

- [Central Search](https://central.sonatype.org/search/) — giao diện tìm kiếm chính thức.
- [REST API cho Central Search](https://central.sonatype.org/search/rest-api-guide/) — truy vấn từ client/script.
- [How to Consume Central](https://central.sonatype.org/consume/) — repository tiêu thụ artifact và cấu hình build tools.
- [Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — các endpoint upload, status, publish và mô hình xác thực.
- [Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/) — các bước xuất bản và quản lý deployment.
- [What Happened to search.maven.org?](https://central.sonatype.org/faq/what-happened-to-search-maven-org/) — khác biệt giữa trải nghiệm tìm kiếm cũ và mới.

Khi làm việc với Maven Central, chọn endpoint theo **hành động thực tế**: dùng **Search UI/API** để tìm GAV, dùng **Maven repository download** để tiêu thụ phiên bản đã phát hành, và dùng **Portal Publisher API** để đưa một bản phát hành qua các bước xác thực và công bố. Phân biệt đúng ba luồng giúp cấu hình build có thể tái tạo, tránh gửi thông tin nhạy cảm sai nơi và kiểm tra release dựa trên bằng chứng phù hợp.

