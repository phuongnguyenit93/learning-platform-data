# Ánh xạ tọa độ sang đường dẫn theo Maven Repository Layout

Khi một ứng dụng khai báo phụ thuộc `groupId:artifactId:version` (GAV), Maven hoặc Gradle phải tìm được các tệp tương ứng trong kho lưu trữ. **Maven Repository Layout** quy định cách chuyển tọa độ thành đường dẫn thư mục và tên tệp nhất quán. Hiểu quy tắc này giúp đọc URL tải thư viện, kiểm tra một bản phát hành lên Maven Central, chẩn đoán lỗi `artifact not found` và đối chiếu sản phẩm mà quy trình CI/CD đã xuất bản.

Bài học thuộc phần **Định danh artifact** của quy trình phân phối thư viện JVM lên Maven Central. Các tọa độ dưới đây là **ví dụ giả định**, dùng để minh họa cấu trúc đường dẫn; chúng không hàm ý các thư viện đó đã được phát hành thật.

## 1. Tọa độ GAV và vai trò của từng thành phần

Một thư viện JVM thường được nhận diện bằng ba thành phần:

| Thành phần | Ví dụ | Ý nghĩa đối với đường dẫn |
| --- | --- | --- |
| `groupId` | `com.example.telemetry` | Nhận diện nhóm/tổ chức; dấu chấm (`.`) được đổi thành dấu gạch chéo (`/`). |
| `artifactId` | `metrics-client` | Tên artifact; giữ nguyên thành một cấp thư mục và là phần đầu tên tệp. |
| `version` | `1.4.2` | Phiên bản được phân phối; là cấp thư mục kế tiếp và là phần tiếp theo của tên tệp. |

Ví dụ GAV:

```text
com.example.telemetry:metrics-client:1.4.2
```

Các dấu hai chấm chỉ dùng để **phân tách tọa độ trong cấu hình phụ thuộc**; chúng không xuất hiện trong đường dẫn kho. `groupId` cũng không tự động chứng minh quyền sở hữu namespace: khi xuất bản lên Maven Central, nhà phát hành còn phải đáp ứng bước xác minh namespace và các yêu cầu phát hành riêng.

Để phân biệt các tệp khác nhau của cùng một phiên bản, một artifact còn có thể có:

- **`extension`**: định dạng tệp, ví dụ `jar`, `pom`, `aar` hoặc `war`.
- **`classifier`** (không bắt buộc): phần bổ sung vào tên tệp, thường là `sources`, `javadoc` hoặc `tests`.

`classifier` và `extension` ảnh hưởng đến **tên tệp**, không thay đổi ba cấp thư mục được suy ra từ GAV. Cấu hình `type` hoặc `packaging` trong Maven có thể ánh xạ sang extension/classifier cụ thể; vì thế không nên mặc định mọi loại artifact đều có đuôi giống tên `type`.

## 2. Công thức ánh xạ cho một bản phát hành thông thường

Với phiên bản release cố định, đường dẫn tương đối theo Maven Repository Layout là:

```text
<groupId: đổi "." thành "/">/<artifactId>/<version>/<artifactId>-<version>[-<classifier>].<extension>
```

Trong công thức trên, phần `[-<classifier>]` chỉ xuất hiện khi tệp có classifier.

Áp dụng cho `com.example.telemetry:metrics-client:1.4.2`:

1. Chuyển `groupId`: `com.example.telemetry` → `com/example/telemetry`.
2. Nối `artifactId` và `version`: `com/example/telemetry/metrics-client/1.4.2/`.
3. Đặt tên tệp: `metrics-client-1.4.2.jar` cho JAR chính.
4. Ghép đường dẫn tương đối vào URL gốc của kho lưu trữ (repository base URL).

Đường dẫn kết quả:

```text
com/example/telemetry/metrics-client/1.4.2/metrics-client-1.4.2.jar
```

Nếu sử dụng URL gốc của kho Maven Central là `https://repo.maven.apache.org/maven2/`, URL **minh họa cách ghép** sẽ là:

```text
https://repo.maven.apache.org/maven2/com/example/telemetry/metrics-client/1.4.2/metrics-client-1.4.2.jar
```

URL minh họa này có thể trả về `404` vì GAV đang dùng là giả định. Quan trọng là **quy tắc ghép URL**, không phải sự tồn tại của artifact ví dụ.

> **Lưu ý:** Chỉ thay dấu chấm **trong `groupId`** bằng dấu `/`. Không thay dấu chấm của `version`, không tách `artifactId` theo dấu gạch nối và không thêm dấu hai chấm vào đường dẫn.

## 3. Một GAV có thể sinh ra nhiều tệp cùng thư mục

Trong cùng thư mục `1.4.2/`, một bản phát hành JAR điển hình có thể gồm:

```text
com/example/telemetry/metrics-client/
├── maven-metadata.xml
└── 1.4.2/
    ├── metrics-client-1.4.2.pom
    ├── metrics-client-1.4.2.jar
    ├── metrics-client-1.4.2-sources.jar
    ├── metrics-client-1.4.2-javadoc.jar
    ├── metrics-client-1.4.2.pom.asc
    ├── metrics-client-1.4.2.jar.asc
    ├── metrics-client-1.4.2-sources.jar.asc
    └── metrics-client-1.4.2-javadoc.jar.asc
```

Đây là **cấu trúc ví dụ**, không phải cam kết mọi kho hoặc mọi loại bản phát hành đều chứa đủ các tệp vừa liệt kê. Ngoài các tệp trên, kho có thể cung cấp checksum dưới các đuôi tương ứng.

| Tệp | Đường dẫn tương đối dưới thư mục phiên bản | Mục đích |
| --- | --- | --- |
| POM | `metrics-client-1.4.2.pom` | Mô tả dự án, tọa độ, giấy phép, nhà phát triển và các phụ thuộc được công bố. |
| JAR chính | `metrics-client-1.4.2.jar` | Chứa mã đã biên dịch hoặc tài nguyên của thư viện Java/Kotlin. |
| JAR mã nguồn | `metrics-client-1.4.2-sources.jar` | Cho IDE và người dùng xem mã nguồn của bản phát hành. |
| JAR tài liệu | `metrics-client-1.4.2-javadoc.jar` | Cung cấp tài liệu API đã đóng gói. |
| Chữ ký | `<tên-tệp>.asc` | Chữ ký OpenPGP tách rời cho tệp được ký; dùng để kiểm tra tính xác thực/toàn vẹn theo khóa tin cậy. |

POM có thể tồn tại mà không có JAR chính, chẳng hạn với artifact có `packaging=pom` để công bố BOM hoặc POM cha. Vì vậy, việc không thấy `artifactId-version.jar` **chưa đủ** để kết luận toàn bộ tọa độ bị lỗi; cần xem `packaging` và kiểu artifact được yêu cầu.

### So sánh đường dẫn khi có classifier

Vẫn dùng một GAV, nhưng chọn nhiều tệp:

```text
# JAR chính (không classifier)
com/example/telemetry/metrics-client/1.4.2/metrics-client-1.4.2.jar

# Mã nguồn (classifier = sources, extension = jar)
com/example/telemetry/metrics-client/1.4.2/metrics-client-1.4.2-sources.jar

# Tài liệu (classifier = javadoc, extension = jar)
com/example/telemetry/metrics-client/1.4.2/metrics-client-1.4.2-javadoc.jar

# POM (extension = pom, không classifier)
com/example/telemetry/metrics-client/1.4.2/metrics-client-1.4.2.pom
```

Không có thư mục `sources/` hoặc `javadoc/` riêng trong Maven Repository Layout chuẩn. Mọi tệp ở ví dụ này cùng nằm dưới thư mục `1.4.2/`.

## 4. Metadata nằm ở đâu và được dùng để làm gì?

Ngoài các tệp của từng phiên bản, một kho Maven thường có `maven-metadata.xml` ở cấp **artifact**:

```text
com/example/telemetry/metrics-client/maven-metadata.xml
```

Metadata tại đây có thể cung cấp các phiên bản hiện có và thông tin như `latest`, `release` hoặc ngày cập nhật. Nó hỗ trợ công cụ tra cứu thông tin phiên bản. Trong khi đó, để lấy POM cụ thể của phiên bản `1.4.2`, công cụ đi vào thư mục phiên bản:

```text
com/example/telemetry/metrics-client/1.4.2/metrics-client-1.4.2.pom
```

**Phân biệt hai loại vị trí:** `maven-metadata.xml` ở cấp artifact dùng để mô tả danh sách/thông tin phiên bản; tệp `artifactId-version.pom` ở cấp phiên bản dùng để mô tả chính bản phát hành ấy.

Một ứng dụng thông thường nên khai báo phiên bản phát hành cụ thể để có khả năng tái lập build tốt hơn. Dù có metadata, một dependency sử dụng version cố định vẫn được ánh xạ vào đúng thư mục phiên bản theo quy tắc trên.

## 5. Phân biệt release và SNAPSHOT

Với **release** như `1.4.2`, tên thư mục phiên bản và phần phiên bản trong tên tệp giống nhau:

```text
.../metrics-client/1.4.2/metrics-client-1.4.2.jar
```

Với **SNAPSHOT** trong kho có hỗ trợ snapshot, phiên bản khai báo có thể là `1.4.3-SNAPSHOT`. Khi kho lưu một snapshot có timestamp, **tên thư mục** vẫn mang base version `1.4.3-SNAPSHOT`, nhưng **tên tệp** chứa phiên bản snapshot đã được giải quyết từ metadata:

```text
.../metrics-client/1.4.3-SNAPSHOT/
    metrics-client-1.4.3-20261130.043012-2.jar
```

Ở ví dụ trên, chuỗi timestamp và build number chỉ mang tính minh họa. Maven có thể dùng metadata trong thư mục snapshot để xác định tệp thực tế. Một số kho có thể sử dụng dạng snapshot không gắn timestamp; không suy ra tên tệp snapshot chỉ bằng cách thay chuỗi một cách máy móc.

**Maven Central là kho phát hành release**: không xuất bản phiên bản `-SNAPSHOT` lên kho release của Maven Central. Khi thử nghiệm bản phát triển, hãy sử dụng một kho snapshot phù hợp; khi phát hành lên Central, chọn phiên bản release cố định và chuẩn bị lại POM, chữ ký cùng các tệp phát hành cần thiết.

## 6. Maven và Gradle dùng cùng quy tắc ánh xạ

Trong Maven, dependency được khai báo bằng XML:

```xml
<dependency>
    <groupId>com.example.telemetry</groupId>
    <artifactId>metrics-client</artifactId>
    <version>1.4.2</version>
</dependency>
```

Trong Gradle Kotlin DSL, cấu hình tương đương là:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example.telemetry:metrics-client:1.4.2")
}
```

Cả hai công cụ hiểu cùng tọa độ. Khi truy cập một repository tương thích Maven, chúng sẽ tìm POM và artifact cần dùng theo Maven Repository Layout. POM cho biết những dependency bắc cầu nào cần được giải quyết; tên tệp JAR, tự nó, không cung cấp đầy đủ thông tin này.

Về phía xuất bản, plugin Maven hoặc Gradle sẽ tạo một bộ artifact theo tọa độ dự án đã cấu hình. Quy trình phát hành lên Maven Central còn phải đảm bảo namespace đã xác minh, POM có metadata phù hợp, có chữ ký và nội dung phát hành được kiểm chứng. **Đường dẫn đúng chỉ là một điều kiện cần**, không có nghĩa bản phát hành sẽ tự động được Central chấp nhận.

## 7. Cách kiểm tra nhanh một artifact trước và sau khi phát hành

Giả sử cấu hình xuất bản khai báo `com.example.telemetry:metrics-client:1.4.2`. Có thể kiểm tra tuần tự:

1. **Đối chiếu POM:** `groupId`, `artifactId` và `version` trong POM phải chỉ đúng tọa độ định xuất bản (cân nhắc cả trường hợp kế thừa từ `parent`).
2. **Tính đường dẫn:** dự kiến có thư mục `com/example/telemetry/metrics-client/1.4.2/` và tệp POM `metrics-client-1.4.2.pom`.
3. **Đối chiếu file phân phối:** với thư viện `jar`, xác nhận JAR chính và, khi áp dụng, JAR `sources`/`javadoc` nằm cùng thư mục phiên bản với tên đúng.
4. **Kiểm tra chữ ký:** các chữ ký tách rời `.asc` phải gắn với đúng tệp được ký; đuôi `.asc` được thêm vào **sau** tên tệp đầy đủ.
5. **Kiểm tra kho và quyền truy cập:** nếu trình quản lý phụ thuộc báo `404`, kiểm tra repository URL, GAV và trạng thái phát hành/đồng bộ trước khi kết luận artifact bị mất.
6. **Thử tiêu thụ phiên bản:** dùng Maven/Gradle khai báo GAV release vừa công bố, kiểm tra công cụ tải và giải quyết dependency thành công.

### Những sai sót thường gặp

| Hiện tượng | Sai lầm phổ biến | Cách sửa |
| --- | --- | --- |
| `404` ở URL artifact | Giữ nguyên `com.example.telemetry` trong path | Chuyển thành `com/example/telemetry`. |
| Tệp `sources` không được tìm thấy | Tạo thư mục `sources/` | Đặt file `metrics-client-1.4.2-sources.jar` ngay trong `1.4.2/`. |
| Bị lệch phiên bản | Thư mục `1.4.2/` nhưng tên JAR là `metrics-client-1.4.3.jar` | Với release, thống nhất version trong POM, đường dẫn và tên tệp. |
| Không tải được POM | Chỉ tải lên JAR chính | Xuất bản POM cùng tọa độ và tên tệp tương ứng. |
| Nhầm namespace với Java package | Dựa vào cấu trúc package bên trong JAR để suy `groupId` | Đọc `groupId` từ cấu hình xuất bản/POM; hai hệ thống tên gọi có thể khác nhau. |
| Bản snapshot không tìm được bằng tên cố định | Giả định `...-SNAPSHOT.jar` luôn là tên file thực tế | Đọc metadata snapshot trong kho có hỗ trợ snapshot. |

## 8. Tự thực hành ánh xạ tọa độ

Cho thư viện giả định sau:

```text
groupId    = dev.team.platform
artifactId = cache-api
version    = 0.9.0
classifier = javadoc
extension  = jar
```

Hãy tự tính: (a) đường dẫn tương đối của JAR tài liệu, (b) đường dẫn POM và (c) đường dẫn metadata cấp artifact.

<details>
<summary>Đáp án và giải thích</summary>

```text
(a) dev/team/platform/cache-api/0.9.0/cache-api-0.9.0-javadoc.jar
(b) dev/team/platform/cache-api/0.9.0/cache-api-0.9.0.pom
(c) dev/team/platform/cache-api/maven-metadata.xml
```

Vì `dev.team.platform` trở thành `dev/team/platform`, toàn bộ tệp của phiên bản `0.9.0` nằm dưới cùng một thư mục. Chỉ tệp tài liệu có hậu tố classifier `-javadoc`; metadata cấp artifact đứng ngoài thư mục phiên bản.

</details>

Điều cốt lõi khi vận hành Maven Central là **tọa độ GAV quyết định cấu trúc thư mục**, còn **classifier và extension quyết định biến thể tệp** trong thư mục đó. Dựa trên quy tắc này, bạn có thể tính trước đường dẫn, so sánh với bundle phát hành và xác định chính xác vị trí cần kiểm tra khi Maven, Gradle hoặc CI/CD gặp lỗi phân phối thư viện.
