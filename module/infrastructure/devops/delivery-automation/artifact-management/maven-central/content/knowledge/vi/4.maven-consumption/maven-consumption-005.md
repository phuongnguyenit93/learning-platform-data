# Đọc cây phụ thuộc để nhận diện các thư viện được kéo theo

Trong dự án Java dùng Maven, thêm một thư viện vào `pom.xml` thường làm xuất hiện nhiều thư viện khác trên classpath. Đây là cơ chế **phụ thuộc bắc cầu** (*transitive dependencies*): Maven đọc POM của thư viện được khai báo, tiếp tục đọc POM của các phụ thuộc mà thư viện đó cần, rồi tính ra tập artifact và phiên bản phù hợp cho từng giai đoạn build.

Vì thế, để đánh giá một dependency tải từ Maven Central, không thể chỉ nhìn danh sách `<dependency>` viết tay. Cần đọc **cây phụ thuộc thực tế đã được Maven giải quyết**, truy ra thư viện nào kéo theo thư viện nào, phân biệt các scope, nhận diện xung đột phiên bản và đánh giá hệ quả đối với ứng dụng hoặc thư viện JVM chuẩn bị phân phối.

Bài học thuộc chương **Sử dụng với Maven**, tập trung vào lệnh `mvn dependency:tree` và quy trình điều tra. Chủ đề này cũng quan trọng khi phát hành thư viện lên Maven Central: POM công bố quyết định một phần dependency graph mà người dùng thư viện của bạn sẽ nhận.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt dependency trực tiếp và dependency bắc cầu; giải thích Maven thu thập phụ thuộc từ các POM.
2. Chạy `mvn dependency:tree`, đọc cú pháp từng dòng, cấp thụt lề và scope.
3. Trả lời câu hỏi “artifact X được thư viện nào kéo vào?” bằng đường đi từ root đến X.
4. Nhận ra một phiên bản được Maven lựa chọn sau quá trình giải quyết xung đột.
5. Giải thích tác dụng của `dependencyManagement`, BOM, `optional` và `exclusions` đối với cây phụ thuộc.
6. Xuất, lọc, so sánh cây khi phân tích lỗi runtime, cập nhật phiên bản hoặc kiểm soát nguồn gốc dependency.

## 2. Từ dependency trực tiếp đến dependency bắc cầu

Giả sử ứng dụng `checkout-app` khai báo `jackson-databind` để chuyển đổi JSON. Artifact này tự cần `jackson-core` và `jackson-annotations`. Ứng dụng chỉ khai báo một dòng Jackson trực tiếp nhưng Maven có thể đưa cả ba thư viện vào tập phụ thuộc đã giải quyết.

```mermaid
flowchart TD
    A["checkout-app<br/>Dự án hiện tại"]
    B["jackson-databind<br/>Khai báo trực tiếp"]
    C["jackson-core<br/>Bắc cầu"]
    D["jackson-annotations<br/>Bắc cầu"]
    E["slf4j-api<br/>Khai báo trực tiếp"]
    A -->|"direct"| B
    A -->|"direct"| E
    B -->|"transitive"| C
    B -->|"transitive"| D
```

| Thuật ngữ | Cách nhận diện | Tác động |
| --- | --- | --- |
| **Direct dependency** | Có khai báo trong `<dependencies>` của POM dự án hiện tại, trực tiếp dưới nút gốc khi in cây | Dự án chủ động yêu cầu thư viện |
| **Transitive dependency** | Là nút ở sâu hơn, do POM của một dependency khác khai báo | Có thể ảnh hưởng đến classpath, bảo mật, license và tương thích |
| **Resolved dependency** | Artifact và phiên bản Maven thực sự chọn sau khi xét scope, mediation, dependency management và các quy tắc khác | Đây là thứ build sẽ dùng ở scope tương ứng |
| **Dependency path** | Chuỗi cạnh từ dự án đến một artifact | Giải thích “ai đã kéo thư viện này vào?” |
| **Dependency graph** | Cấu trúc quan hệ đầy đủ; cùng một artifact có thể có nhiều đường dẫn | Khi in dạng cây, Maven có thể gom hoặc bỏ các nút trùng/xung đột |

Cây phụ thuộc không chỉ là danh sách các tệp JAR đã tải xuống. Nó là kết quả Maven **giải quyết mô hình phụ thuộc** theo metadata của các POM, parent POM, BOM, phiên bản, profile và cấu hình Maven có hiệu lực.

## 3. Ví dụ có thể dùng để thực hành

Xét một dự án Maven có GAV `dev.example:checkout-app:1.0.0` và phần `dependencies` sau trong `pom.xml`:

```xml
<dependencies>
  <dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.17.2</version>
  </dependency>

  <dependency>
    <groupId>org.slf4j</groupId>
    <artifactId>slf4j-api</artifactId>
    <version>2.0.13</version>
  </dependency>

  <dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.10.2</version>
    <scope>test</scope>
  </dependency>
</dependencies>
```

Các tọa độ trên minh họa phiên bản cụ thể để học cách đọc kết quả; không hàm ý đây là các phiên bản nên chọn cho dự án mới. Khi làm dự án thật, xác minh lại phiên bản, yêu cầu Java, lỗ hổng đã biết và tính tương thích.

Chạy trong thư mục chứa `pom.xml`:

```bash
mvn dependency:tree
```

Đầu ra giản lược dưới đây là **minh họa theo cấu trúc thường gặp**, đã lược bớt các nhánh JUnit để tập trung vào cách đọc; đầu ra thực tế có thể khác theo plugin, POM và môi trường:

```text
[INFO] dev.example:checkout-app:jar:1.0.0
[INFO] +- com.fasterxml.jackson.core:jackson-databind:jar:2.17.2:compile
[INFO] |  +- com.fasterxml.jackson.core:jackson-annotations:jar:2.17.2:compile
[INFO] |  \- com.fasterxml.jackson.core:jackson-core:jar:2.17.2:compile
[INFO] +- org.slf4j:slf4j-api:jar:2.0.13:compile
[INFO] \- org.junit.jupiter:junit-jupiter:jar:5.10.2:test
[INFO]    +- org.junit.jupiter:junit-jupiter-api:jar:5.10.2:test
[INFO]    \- ... (các nhánh JUnit khác đã lược bớt)
```

**Kết luận trực tiếp từ ví dụ:** `jackson-core` và `jackson-annotations` không xuất hiện trong danh sách ba dependency do ứng dụng khai báo, nhưng xuất hiện trong cây vì `jackson-databind` yêu cầu chúng. Nếu chúng có lỗ hổng hay xung đột, ứng dụng vẫn có thể chịu ảnh hưởng dù người phát triển không ghi chúng trong POM của mình.

## 4. Đọc chính xác một dòng trên cây

Xét dòng:

```text
[INFO] |  \- com.fasterxml.jackson.core:jackson-core:jar:2.17.2:compile
```

Có thể tách như sau:

| Phần | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Tiền tố | `[INFO]` | Mức log của Maven; không thuộc tọa độ artifact |
| Ký tự cây | `&#124;  \-` | Nút con cuối cùng ở nhánh này; đường thụt lề cho biết cha |
| `groupId` | `com.fasterxml.jackson.core` | Namespace của artifact |
| `artifactId` | `jackson-core` | Tên artifact |
| `type` | `jar` | Loại artifact |
| `version` | `2.17.2` | Phiên bản đã được chọn trong kết quả này |
| `scope` | `compile` | Scope có hiệu lực ở dự án đang phân tích |

Dạng phổ biến là `groupId:artifactId:type:version:scope`. Với artifact có classifier, một số đầu ra có thể có thêm thành phần classifier trước phiên bản, ví dụ `groupId:artifactId:jar:tests:version:test`. Không đếm số dấu hai chấm theo giả định rằng mọi artifact luôn có đúng năm trường.

Các ký tự ở đầu dòng cho biết quan hệ phân cấp:

- `+-`: một nút con, sau nó còn ít nhất một nút cùng cấp.
- `\-`: nút con cuối cùng của cha trong phần cây đang in.
- `|`: tiếp tục vẽ nhánh của cấp cha hoặc tổ tiên.
- Khoảng trắng và độ thụt lề: xác định nút cha gần nhất, không dựa vào tên thư viện.

Ví dụ, `jackson-core` nằm sau `jackson-databind` ở cấp sâu hơn một, nên đường đi là:

```text
checkout-app
  -> jackson-databind
      -> jackson-core
```

Trong khi đó, `slf4j-api` bắt đầu ở cùng cấp với `jackson-databind`, nên là dependency **trực tiếp** của ứng dụng.

**Mẹo khi đọc cây dài:** bắt đầu từ tên artifact cần tìm, đi ngược các cấp thụt lề về phía trên cho đến khi gặp root. Ghi lại toàn bộ đường đi. Nếu chỉ sao chép tên artifact và phiên bản mà bỏ đường đi, bạn sẽ không biết ai đã mang nó vào dự án.

## 5. Các lệnh quan trọng khi điều tra

Lệnh `dependency:tree` là một goal của **Apache Maven Dependency Plugin**. Có thể chạy qua tên rút gọn hoặc dùng tọa độ plugin với phiên bản cụ thể khi muốn kết quả ổn định giữa các môi trường.

| Mục tiêu | Lệnh |
| --- | --- |
| In cây toàn dự án | `mvn dependency:tree` |
| Chỉ xem một nhóm/thư viện | `mvn dependency:tree -Dincludes=com.fasterxml.jackson.core:jackson-core` |
| Xem nhánh liên quan một namespace | `mvn dependency:tree -Dincludes=com.fasterxml.jackson.core` |
| Lọc theo scope runtime | `mvn dependency:tree -Dscope=runtime` |
| Ghi kết quả text ra tệp | `mvn dependency:tree -DoutputFile=target/dependency-tree.txt` |
| Xuất JSON bằng plugin hỗ trợ | `mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree -DoutputType=json -DoutputFile=target/dependency-tree.json` |

Dùng `-Dincludes` để tìm “thư viện X đến từ đâu?” nhanh hơn trong dự án có hàng trăm artifact. Cú pháp bộ lọc là `groupId:artifactId:type:version`; các thành phần phía sau có thể lược bỏ, và bộ lọc hỗ trợ `*` ở các thành phần. Ví dụ:

```bash
# Tìm mọi artifact có groupId bắt đầu bằng com.fasterxml.jackson
mvn dependency:tree -Dincludes=com.fasterxml.jackson.*

# Tập trung vào Jackson Core: giữ phần đường đi liên quan
mvn dependency:tree -Dincludes=com.fasterxml.jackson.core:jackson-core

# Đối chiếu các dependency của classpath runtime
mvn dependency:tree -Dscope=runtime

# Lấy đầu ra JSON cho công cụ phân tích khác
mvn org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree \
  -DoutputType=json \
  -DoutputFile=target/dependency-tree.json
```

Khối lệnh trên dùng cú pháp nối dòng của shell kiểu Bash; trên PowerShell có thể viết lệnh JSON trên một dòng để tránh khác biệt ký tự nối dòng.

**Giới hạn của bộ lọc:** `-Dincludes` giúp xem những nhánh phù hợp trong **kết quả đã resolve**, chứ không chứng minh không tồn tại yêu cầu phiên bản khác đã bị loại trong quá trình mediation. `-Dscope` lọc theo scope Maven giải quyết trong dự án đang xem; nó không phải phép quét toàn bộ nội dung các repository.

Với dự án nhiều module (*multi-module reactor*), có thể chọn module cụ thể:

```bash
mvn -pl :checkout-app dependency:tree
```

Tùy cấu trúc dự án, cần build/install các module phụ thuộc trước để resolve đầy đủ. Tùy chọn `-am` sẽ thêm các module mà module được chọn cần, nhưng đồng thời lệnh có thể xuất nhiều cây; phải xác định chính xác phần có root `checkout-app`.

### Còn `-Dverbose` thì sao?

Một số tài liệu dùng `mvn dependency:tree -Dverbose` để hiển thị cả các nhánh bị bỏ do trùng hay xung đột. Khả năng hiển thị này **phụ thuộc phiên bản plugin**: từng có các phiên bản 3.x không thực hiện chế độ verbose như plugin 2.x, dù tham số xuất hiện trong tài liệu của một số bản. Không coi `-Dverbose` là bằng chứng luôn đầy đủ. Để chẩn đoán lựa chọn phiên bản, hãy dựa trên cây đã resolve, các POM có liên quan, `dependencyManagement` và công cụ kiểm tra convergence; khi cần đọc những nhánh bị bỏ, kiểm tra rõ tính năng của đúng plugin version đang sử dụng.

## 6. Scope quyết định thư viện có mặt ở đâu

Mỗi dependency có scope quy định classpath được dùng ở compile, runtime hoặc test. Các scope xuất hiện trong cây là **scope sau khi Maven tính truyền dẫn**, có thể khác scope khai báo của thư viện trung gian.

| Scope | Dùng ở đâu trong dự án hiện tại? | Ý nghĩa khi đọc cây |
| --- | --- | --- |
| `compile` | Compile, runtime, test; mặc định nếu không chỉ định | Thư viện thường cần cho cả build và chạy ứng dụng |
| `runtime` | Runtime và test, không cần trực tiếp để compile | Chẳng hạn JDBC driver chỉ được nạp khi chạy |
| `test` | Compile và chạy test | Thường không được phân phối như dependency cần thiết của consumer |
| `provided` | Compile và test; môi trường chạy dự kiến cung cấp | Không nằm trên runtime classpath do Maven cung cấp; không truyền như dependency thông thường cho consumer |
| `system` | Trỏ đến file máy cục bộ, không resolve từ repository | Cần đặc biệt cẩn trọng về tính tái lập; ít nên dùng |
| `import` | Chỉ trong `dependencyManagement` với POM type | Nhập các ràng buộc phiên bản từ BOM, không phải một JAR runtime |

Đọc scope cùng **đường đi**. Ví dụ, nếu ứng dụng phụ thuộc `A` scope `compile`, còn `A` phụ thuộc `B` scope `runtime`, thì `B` thường xuất hiện với scope `runtime` trong ứng dụng. Các dependency `test` hoặc `provided` của `A` không mặc nhiên trở thành dependency runtime của ứng dụng.

```mermaid
flowchart LR
    P["Ứng dụng P"] -->|"compile"| A["Thư viện A"]
    A -->|"runtime"| B["Driver B"]
    A -. "test của A: không kéo sang P" .-> T["Framework test T"]
```

Ví dụ JUnit trong `checkout-app` là dependency trực tiếp scope `test`. Nó có thể xuất hiện trong cây mặc định để Maven chạy kiểm thử, nhưng không có nghĩa consumer của thư viện `checkout-app` cũng cần JUnit khi chạy.

Không nhìn thấy một thư viện khi lọc `runtime` có thể do scope, optional, exclusions hoặc dependency mediation. Cần kiểm tra nguyên nhân trước khi cho rằng thư viện “không tồn tại”.

## 7. Tại sao cùng một artifact có thể được nhiều nhánh yêu cầu?

Một ứng dụng có thể phụ thuộc `service-client` và `reporting-adapter`. Hai thư viện này cùng cần `common-util` nhưng đòi các phiên bản khác nhau. Maven không đơn giản giữ cả hai phiên bản độc lập cho cùng một artifact trên classpath đã resolve; nó áp dụng quy tắc **dependency mediation** để chọn phiên bản phù hợp với chính sách Maven.

Ví dụ giả lập:

```text
dev.example:checkout-app:jar:1.0.0
+- dev.example:service-client:jar:1.0.0:compile
|  \- dev.example:common-util:jar:1.0.0:compile
\- dev.example:reporting-adapter:jar:1.0.0:compile
   \- dev.example:connector-core:jar:1.0.0:compile
      \- dev.example:common-util:jar:2.0.0:compile
```

Cấu trúc trên mô tả **hai đường yêu cầu trước khi mediation**. Cây kết quả thường chỉ hiển thị phiên bản được chọn, hoặc có chú thích các nhánh bị bỏ nếu chế độ/plugin hỗ trợ.

- Đường 1: `checkout-app → service-client → common-util:1.0.0` có độ sâu 2.
- Đường 2: `checkout-app → reporting-adapter → connector-core → common-util:2.0.0` có độ sâu 3.
- Với quy tắc **nearest definition**, Maven chọn `common-util:1.0.0` vì nằm gần dự án hơn.
- Nếu hai đường yêu cầu có cùng độ sâu, **đường xuất hiện trước theo thứ tự khai báo dependency** thường thắng.

```mermaid
flowchart TD
    P["checkout-app (gốc)"]
    A["service-client"]
    B["reporting-adapter"]
    C["connector-core"]
    D1["common-util 1.0<br/>độ sâu 2 — được chọn"]
    D2["common-util 2.0<br/>độ sâu 3 — bị mediation loại"]
    P --> A
    P --> B
    A --> D1
    B --> C
    C --> D2
```

Điểm cần tránh: thư viện ở phiên bản mới hơn **không mặc nhiên thắng**; Maven không “chọn phiên bản lớn nhất”. Nếu `reporting-adapter` gọi API chỉ có ở `common-util:2.0.0`, lúc chạy có thể xuất hiện `NoSuchMethodError` hoặc `NoClassDefFoundError` dù project vẫn compile được một phần.

### Cách chủ động kiểm soát phiên bản

Nếu project cần chọn `common-util:2.0.0` sau khi xác nhận tương thích, có thể quản lý phiên bản trong POM:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>dev.example</groupId>
      <artifactId>common-util</artifactId>
      <version>2.0.0</version>
    </dependency>
  </dependencies>
</dependencyManagement>
```

`dependencyManagement` **quản lý phiên bản khi artifact được tham chiếu**; nó không tự bổ sung một dependency nếu không có nhánh nào cần đến artifact. Quy tắc quản lý phiên bản có hiệu lực trong POM dự án có thể ưu tiên hơn mediation của các dependency bắc cầu.

Nếu mã nguồn `checkout-app` **trực tiếp import class** từ `common-util`, nên khai báo nó trong `<dependencies>`, vì đây đã là dependency trực tiếp thực sự. Một dependency được tình cờ kéo qua thư viện khác có thể biến mất khi nâng cấp thư viện trung gian.

**Không ép một phiên bản chỉ để làm đẹp cây.** Sau khi chọn lại phiên bản, chạy unit/integration tests và kiểm tra binary compatibility với mọi thư viện sử dụng chung artifact đó.

## 8. Vai trò của BOM và effective POM

Nhiều dự án không khai báo phiên bản ở từng dependency vì parent POM hoặc BOM đã quản lý chúng.

Ví dụ mô tả:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>dev.example</groupId>
      <artifactId>platform-bom</artifactId>
      <version>2.1.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

Nếu BOM quản lý `common-util`, Maven sẽ tham khảo phiên bản được quản lý khi giải quyết phụ thuộc có liên quan. **BOM import không xuất hiện như một JAR runtime**: đó là nguồn quy tắc cấu hình cho quá trình chọn phiên bản.

Để tìm quy tắc đang có hiệu lực, có thể tạo effective POM:

```bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
```

Đọc mục `<dependencyManagement>` và `<dependencies>` trong file này để xác định phiên bản do POM hiện tại, parent hoặc BOM cung cấp. Cần nhớ effective POM là **mô hình cấu hình**; `dependency:tree` mới mô tả **tập phụ thuộc được resolve**. Đối chiếu cả hai giúp giải thích vì sao Maven chọn một phiên bản khác với phiên bản từng thư viện trung gian khai báo.

Nếu dự án có nhiều profile, kết quả có thể khác theo profile đang bật. Hãy ghi nhận lệnh Maven, module, profile, `settings.xml` liên quan và phiên bản Maven/plugin khi so sánh giữa môi trường phát triển và CI.

## 9. Optional và exclusion thay đổi đường truyền phụ thuộc thế nào?

Không phải mọi dependency được khai báo trong POM của một thư viện đều tự động đi tiếp đến ứng dụng sử dụng thư viện đó.

### Dependency `optional`

Giả sử `adapter-api` hỗ trợ cơ sở dữ liệu thông qua một driver tùy chọn. Nếu POM của `adapter-api` đánh dấu driver với `<optional>true</optional>`, ứng dụng dùng `adapter-api` không mặc nhiên nhận driver đó.

```xml
<!-- Ví dụ nằm trong POM của thư viện adapter-api -->
<dependency>
  <groupId>dev.example</groupId>
  <artifactId>optional-driver</artifactId>
  <version>1.0.0</version>
  <optional>true</optional>
</dependency>
```

Nếu ứng dụng thực sự cần driver, nó phải khai báo driver trực tiếp. `optional` không có nghĩa driver “tự phát hiện khi cần”; đây là quy tắc hạn chế **lan truyền dependency** sang consumer.

### Dependency `exclusions`

Giả sử ứng dụng dùng `legacy-adapter` nhưng cần bỏ thư viện `legacy-logger` mà adapter kéo theo, do đã xác định adapter không cần nhánh đó trong cách sử dụng hiện tại:

```xml
<dependency>
  <groupId>dev.example</groupId>
  <artifactId>legacy-adapter</artifactId>
  <version>1.0.0</version>
  <exclusions>
    <exclusion>
      <groupId>dev.example</groupId>
      <artifactId>legacy-logger</artifactId>
    </exclusion>
  </exclusions>
</dependency>
```

Exclusion nằm **trên cạnh** từ ứng dụng đến `legacy-adapter`; nó ngăn `legacy-logger` đi vào theo nhánh này. Nếu một dependency khác vẫn kéo `legacy-logger` vào, artifact đó có thể tiếp tục xuất hiện trong cây.

Sau exclusion, chạy lại:

```bash
mvn dependency:tree -Dincludes=dev.example:legacy-logger
mvn test
```

Nếu mất thư viện làm runtime thiếu class, exclusion có thể gây lỗi. Phải hiểu trách nhiệm của thư viện bị loại trước khi dùng nó như giải pháp dập xung đột.

## 10. Quy trình truy ngược một thư viện xuất hiện ngoài dự kiến

**Tình huống:** bộ quét của pipeline thông báo có artifact `org.example:legacy-codec` cần kiểm tra. Nhóm không thấy GAV đó trong `pom.xml` của ứng dụng. Tránh kết luận ngay đây là artifact “tự phát sinh” hoặc do Maven Central tự thêm.

Thực hiện các bước:

1. **Chọn đúng module và cấu hình build.** Chạy cây với Maven, profile, JDK và các POM giống CI.
2. **Lọc đúng GAV.** Dùng `mvn dependency:tree -Dincludes=org.example:legacy-codec` để tìm nhánh chứa artifact.
3. **Lần theo cha.** Đọc các mức thụt lề từ root đến `legacy-codec`; ghi ai khai báo dependency và tại mức sâu nào.
4. **Kiểm tra scope và version.** Phân biệt `compile`, `runtime`, `test`; kiểm tra phiên bản resolved có khớp với version được báo cáo.
5. **Tìm nguồn điều khiển phiên bản.** Đối chiếu POM của thư viện trung gian, effective POM, BOM và dependency management.
6. **Quyết định hành động.** Nâng cấp dependency trực tiếp, đổi thư viện trung gian, quản lý phiên bản tương thích hoặc loại nhánh không cần thiết nếu có bằng chứng an toàn.
7. **Chạy lại cây và kiểm thử.** Xác nhận GAV mong muốn, binary/runtime compatibility và không còn lỗi.

Ví dụ đầu ra giả lập:

```text
[INFO] dev.example:checkout-app:jar:1.0.0
[INFO] \- dev.example:payment-sdk:jar:4.0.0:compile
[INFO]    \- dev.example:protocol-adapter:jar:2.1.0:compile
[INFO]       \- org.example:legacy-codec:jar:0.9.0:runtime
```

Có thể viết báo cáo điều tra chính xác:

> `legacy-codec:0.9.0` được kéo theo theo đường `checkout-app → payment-sdk:4.0.0 → protocol-adapter:2.1.0 → legacy-codec:0.9.0`, với scope runtime trong ứng dụng. Cần kiểm tra phiên bản `payment-sdk`/`protocol-adapter` tương thích để loại bỏ hoặc cập nhật dependency này.

Báo cáo như vậy có thể hành động được; ghi mỗi tên artifact mà không có đường đi thì chưa xác định được nguyên nhân.

## 11. Khi cây phụ thuộc không giải thích được mọi thứ

`mvn dependency:tree` rất hữu ích nhưng không phải công cụ tổng hợp mọi nguồn thư viện trên classpath và không tự xác thực nguồn gốc artifact:

| Hiện tượng | Điều cần bổ sung |
| --- | --- |
| Artifact không hiện trong cây | Kiểm tra scope, optional, exclusion, profile, module, artifact type và quy trình resolve |
| JAR có mặt trong application bundle nhưng không hiện như project dependency | Kiểm tra plugin đóng gói, shading, copy thủ công hoặc dependency của plugin |
| Cùng một class tồn tại trong nhiều JAR | Phân tích nội dung JAR, shading và cảnh báo duplicate classes; một GAV duy nhất không loại trừ class trùng |
| Máy local chạy được nhưng CI lỗi | So sánh effective POM, settings, mirror, profile, snapshot, JDK và cache |
| Một artifact có nhiều đường yêu cầu phiên bản | Phân tích mediation, dependency management và kiểm tra convergence |
| Có GAV nhưng không biết tải từ repository nào | Kiểm tra repositories/mirrors trong POM/settings và log resolve; cây không ghi đầy đủ URL nguồn tải |
| Muốn kết luận artifact an toàn | Cần thêm dữ liệu CVE, license, provenance, chữ ký/checksum và policy của tổ chức |

Hai công cụ có thể bổ trợ trong một số trường hợp:

```bash
# Cảnh báo dependency được dùng mà chưa khai báo trực tiếp
# hoặc đã khai báo nhưng công cụ không phát hiện sử dụng:
mvn dependency:analyze

# Kiểm tra quy tắc build đã được tổng hợp sau kế thừa và profile:
mvn help:effective-pom -Doutput=target/effective-pom.xml
```

`dependency:analyze` dựa vào phân tích sử dụng bytecode nên có giới hạn với reflection, ServiceLoader, annotation processing hoặc tải lớp động. Không xóa một dependency chỉ vì lệnh báo “unused declared” khi có bằng chứng nó cần tại runtime.

Đối với xung đột phức tạp, dự án có thể dùng quy tắc **Dependency Convergence** của Maven Enforcer Plugin để phát hiện nhiều nhánh yêu cầu các phiên bản không thống nhất. Quy tắc này cho thêm tín hiệu chất lượng, không thay cho việc xác nhận API/binary compatibility.

## 12. Đọc cây trước khi xuất bản thư viện lên Maven Central

Nếu `checkout-app` trở thành một thư viện tái sử dụng, POM sau khi phát hành sẽ là đầu vào để Maven của **consumer** tính phụ thuộc bắc cầu. Vì vậy, người xuất bản cần đánh giá dependency tree từ góc nhìn “người dùng sẽ tải thêm gì?”:

- Dùng `compile` cho API hoặc thư viện thực sự cần được truyền cho consumer, tránh mở rộng bề mặt phụ thuộc vô ích.
- Chọn `provided` nếu môi trường tiêu thụ thực sự có nghĩa vụ cung cấp một API/JAR; tài liệu phải nói rõ kỳ vọng này.
- Chỉ đặt `optional` khi tính năng thực sự tùy chọn và consumer có thể chọn không nhận dependency đó.
- Kiểm tra version alignment/BOM để giảm rủi ro nhiều nhánh mang các phiên bản khác nhau.
- Tránh đưa dependency chỉ dành cho test vào phần dependency runtime của thư viện.
- Lưu cây resolved hoặc JSON trong CI của bản phát hành làm dữ liệu đối chiếu khi đổi version.

Maven Central lưu và phân phối các artifact/POM do publisher công bố; thông tin POM quyết định các cạnh phụ thuộc mà công cụ của consumer sẽ sử dụng. Tuy nhiên, resolved tree còn phụ thuộc POM gốc, BOM, profile và quy tắc của consumer. Vì thế, **không thể cam kết mọi consumer sẽ dùng chính xác mọi phiên bản trong cây của dự án tác giả**.

Để kiểm chứng một bản phát hành, tạo một consumer nhỏ, khai báo GAV đã publish, chạy `mvn dependency:tree` rồi thử tính năng quan trọng. Điều đó giúp xác nhận cả khả năng tải artifact từ repository lẫn đồ thị dependency thực tế mà người dùng nhận.

## 13. Bài thực hành: xác định ai kéo thư viện vào dự án

**Đề bài:** Dự án giả lập `inventory-service` có dependency trực tiếp `catalog-sdk:2.0.0` và `report-sdk:3.0.0`. Đầu ra sau là sơ đồ **các đường yêu cầu** trước khi Maven chọn phiên bản cuối:

```text
dev.example:inventory-service:jar:1.0.0
+- dev.example:catalog-sdk:jar:2.0.0:compile
|  \- dev.example:common-model:jar:1.4.0:compile
\- dev.example:report-sdk:jar:3.0.0:compile
   \- dev.example:common-model:jar:2.0.0:compile
```

Hãy trả lời:

1. Có bao nhiêu dependency trực tiếp? Thư viện nào là dependency bắc cầu?
2. Có bao nhiêu đường từ root đến `common-model`? Độ sâu của từng đường?
3. Nếu không có dependency management hoặc khai báo trực tiếp cho `common-model`, phiên bản nào được chọn theo quy tắc của Maven? Vì sao?
4. Nếu hoán đổi thứ tự khai báo `catalog-sdk` và `report-sdk` trong POM, kết quả có thể thay đổi không?
5. Nếu mã nguồn `inventory-service` import class từ `common-model`, cần thay đổi gì trong POM để diễn đạt đúng quan hệ phụ thuộc?
6. Sau khi quản lý `common-model:2.0.0`, cần kiểm tra điều gì trước khi chấp nhận bản release?

**Gợi ý đối chiếu:**

| Câu | Đáp án mong đợi |
| --- | --- |
| 1 | Hai dependency trực tiếp: `catalog-sdk` và `report-sdk`. `common-model` là bắc cầu. |
| 2 | Hai đường; mỗi đường có độ sâu 2, đi qua một SDK. |
| 3 | Chọn `common-model:1.4.0` vì hai đường cùng độ sâu và `catalog-sdk` được khai báo trước. |
| 4 | Có thể: khi các đường cùng độ sâu và không có quy tắc ưu tiên cao hơn, đường được khai báo trước thắng. |
| 5 | Khai báo `common-model` là dependency trực tiếp với phiên bản đã xác nhận tương thích, hoặc sử dụng version từ `dependencyManagement` phù hợp. |
| 6 | Kiểm thử toàn diện để bảo đảm cả hai SDK chạy được với `common-model:2.0.0`; đánh giá API/binary compatibility. |

**Bài mở rộng:** Tạo một dự án Maven thật có Jackson Databind, in cây đầy đủ và trả lời: những artifact Jackson nào được thêm theo đường bắc cầu; chúng ở scope nào; phiên bản của chúng có nhất quán không? Sau đó xuất JSON, so sánh với text và viết một báo cáo điều tra ngắn gồm GAV, đường phụ thuộc và kết quả kiểm thử.

## 14. Checklist đọc dependency tree trước khi merge hoặc phát hành

- [ ] Chạy trên đúng module, profile và phiên bản Maven/plugin mà CI sử dụng.
- [ ] Xác định dependency trực tiếp, bắc cầu và đường đến các thư viện quan trọng.
- [ ] Kiểm tra phiên bản resolved và những thư viện có khả năng xung đột.
- [ ] Phân biệt `compile`, `runtime`, `test` và `provided` trước khi đánh giá classpath.
- [ ] Đối chiếu BOM, parent và `dependencyManagement` nếu phiên bản khác mong đợi.
- [ ] Giải thích mọi exclusion/optional quan trọng, kiểm tra lại sau thay đổi.
- [ ] Kiểm thử ứng dụng trong môi trường phù hợp, nhất là sau khi nâng version.
- [ ] Lưu bằng chứng GAV, đường phụ thuộc và kết quả CI cho lần phát hành.

## 15. Tài liệu tham khảo chính thức

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism): phụ thuộc bắc cầu, mediation, scope, dependency management, optional, exclusion.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): tham số `includes`, `excludes`, `scope`, `outputFile`, `outputType`.
- [Apache Maven Dependency Plugin — Tree Output Formats](https://maven.apache.org/plugins/maven-dependency-plugin/examples/tree-mojo.html): cách xuất DOT, GraphML, TGF và JSON.
- [Apache Maven Dependency Plugin — Usage](https://maven.apache.org/plugins/maven-dependency-plugin/usage.html): cách chạy goal và đọc cây dependency đã resolve.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): cách khai báo dependencies, dependency management và cấu trúc POM.
- [Apache Maven Enforcer Plugin — Dependency Convergence](https://maven.apache.org/enforcer/enforcer-rules/dependencyConvergence.html): phát hiện các yêu cầu phiên bản không hội tụ.

Các ví dụ GAV thuộc `dev.example`, `org.example` và các cây giả lập chỉ để giải thích quan hệ dependency. Khi áp dụng vào dự án thật, thay bằng tọa độ có thực và đọc đầu ra Maven do chính dự án sinh ra.
