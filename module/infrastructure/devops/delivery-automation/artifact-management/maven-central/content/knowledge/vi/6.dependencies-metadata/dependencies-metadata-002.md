# Vai trò của scope, optional và exclusions trong POM

Khi một dự án JVM sử dụng Maven, tệp `pom.xml` không chỉ cho Maven biết **cần tải thư viện nào**. POM còn mô tả **thư viện cần thiết ở giai đoạn nào**, **phụ thuộc nào được phép truyền sang dự án sử dụng**, và **nhánh phụ thuộc nào bị loại khỏi quá trình giải quyết**. Ba cơ chế thường gặp là `<scope>`, `<optional>` và `<exclusions>`.

Đây là một phần của *hợp đồng phân phối* khi xuất bản thư viện lên Maven Central. Nếu thư viện được phát hành với POM sai, người dùng có thể nhận quá nhiều JAR, không nhận đủ thư viện cần chạy, gặp xung đột phiên bản hoặc khó kiểm tra nguồn gốc của những artifact được kéo theo. Vì vậy, cần thiết kế metadata cùng với API và quy trình build, ký, publish và kiểm chứng bản phát hành.

Bài thuộc chương **Phụ thuộc và siêu dữ liệu**, đi từ mô hình phụ thuộc bắc cầu đến quy tắc thực thi của Maven, rồi áp dụng cho một thư viện JVM có nhiều tính năng và một ứng dụng sử dụng thư viện đó.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt dependency trực tiếp, dependency bắc cầu và scope có hiệu lực trong một dự án.
2. Xác định khi nào chọn `compile`, `runtime`, `provided`, `test`, `system` và `import`.
3. Dùng bảng quy tắc truyền dẫn để dự đoán dependency nào sẽ xuất hiện trên classpath của consumer.
4. Hiểu vì sao `optional=true` vẫn cho phép dự án phát hành sử dụng thư viện, nhưng không tự động đưa thư viện đó sang consumer.
5. Viết `<exclusions>` tại đúng dependency mang artifact không mong muốn vào và nhận biết các đường đi khác còn tồn tại.
6. Phân biệt `scope`, `optional`, `exclusions` với `dependencyManagement` và quy tắc chọn phiên bản.
7. Kiểm chứng thay đổi POM bằng `mvn dependency:tree`, effective POM, build và test.
8. Đánh giá metadata trước khi xuất bản thư viện lên Maven Central để người dùng nhận được dependency graph dự kiến.

## 2. Dependency trong POM là một quan hệ có metadata

Xét thư viện giả định `dev.example:report-sdk:1.0.0`. Nó dùng một API ghi log ở lõi, hỗ trợ JSON theo tùy chọn, có adapter Servlet và dùng một test framework để kiểm thử.

```mermaid
flowchart TD
    SDK["report-sdk (publisher)"]
    LOG["logging-api<br/>dùng trong code chính"]
    JSON["json-parser<br/>chỉ phục vụ tính năng JSON"]
    SERVLET["servlet-api<br/>container cung cấp"]
    TEST["test-framework<br/>chỉ dùng khi kiểm thử"]
    APP["reporting-app (consumer)"]
    SDK -->|"compile"| LOG
    SDK -->|"compile, optional=true"| JSON
    SDK -->|"provided"| SERVLET
    SDK -->|"test"| TEST
    APP -->|"phụ thuộc report-sdk"| SDK
```

Người viết `report-sdk` cần tự đặt câu hỏi: Khi ứng dụng `reporting-app` thêm một dependency đến SDK, nên tự động nhận **cái gì**, và ứng dụng phải tự khai báo **cái gì**?

- `logging-api` là phần cần thiết của lõi SDK, nên thường được truyền sang consumer.
- `json-parser` chỉ cần khi consumer bật tính năng JSON; nó có thể được khai báo là optional để consumer lựa chọn.
- `servlet-api` đã do servlet container cung cấp; SDK cần nó lúc biên dịch nhưng không nên bắt mọi consumer tự động tải nó ở runtime.
- `test-framework` chỉ phục vụ bài kiểm thử của SDK, không phải thành phần runtime của consumer.

Tất cả các quan hệ trên nằm trong `<dependencies>` của POM, nhưng Maven diễn giải chúng khác nhau dựa trên các trường metadata.

Một dependency điển hình:

```xml
<dependency>
  <groupId>org.slf4j</groupId>
  <artifactId>slf4j-api</artifactId>
  <version>2.0.13</version>
  <scope>compile</scope>
  <optional>false</optional>
</dependency>
```

Ở đây, `groupId`, `artifactId` và `version` xác định artifact; `scope` và `optional` chi phối classpath và khả năng truyền dẫn. `<exclusions>`, nếu có, nằm bên trong dependency này để điều chỉnh **nhánh phụ thuộc bên dưới artifact được khai báo**.

## 3. Scope: thư viện cần ở giai đoạn nào?

**Scope** giúp Maven quyết định khi nào đưa artifact vào classpath và cách truyền các phụ thuộc bắc cầu của nó. Scope mặc định khi bỏ `<scope>` là `compile`.

| Scope | Trong chính dự án khai báo | Truyền đến dự án khác? | Tình huống điển hình |
| --- | --- | --- | --- |
| `compile` | Có ở classpath compile, runtime và test | Có; scope còn có thể được điều chỉnh khi qua nhánh phụ thuộc | API hoặc thư viện mà code chính cần |
| `runtime` | Có ở runtime và test; không nằm trong compile classpath thông thường | Có theo quy tắc truyền dẫn | JDBC driver, implementation được nạp khi chạy |
| `provided` | Có khi compile và test; không được Maven đưa vào runtime classpath | Không truyền như dependency trực tiếp của thư viện publisher | Servlet API, API do container hoặc môi trường cung cấp |
| `test` | Chỉ cho biên dịch/chạy test | Không truyền sang consumer | JUnit, AssertJ, thư viện tạo dữ liệu test |
| `system` | Dùng tệp tại `systemPath` trên máy, không được Maven resolve từ repository | Không phù hợp để chia sẻ thư viện qua repository | Trường hợp lịch sử/đặc biệt; nên tránh |
| `import` | Chỉ hợp lệ với dependency `<type>pom</type>` bên trong `<dependencyManagement>` | Nhập danh sách version/ràng buộc từ BOM; không tạo JAR runtime | Quản lý tập phiên bản đồng bộ |

Cần phân biệt ba khái niệm: **được dùng để biên dịch**, **có mặt lúc chạy**, và **được truyền đến người dùng thư viện**. Một dependency có thể tham gia bước biên dịch của publisher nhưng không tự động hiện trên classpath runtime của consumer.

### 3.1. Compile

`compile` là lựa chọn mặc định. Mã nguồn chính (`src/main/java`) sử dụng thư viện để biên dịch và/hoặc chạy ứng dụng.

```xml
<dependency>
  <groupId>org.slf4j</groupId>
  <artifactId>slf4j-api</artifactId>
  <version>2.0.13</version>
</dependency>
```

Không ghi scope tương đương `<scope>compile</scope>`. Nếu thư viện `report-sdk` công bố dependency này trong POM với `compile`, consumer Maven thường nhận nó theo quan hệ bắc cầu. Đây là lựa chọn hợp lý cho API mà SDK sử dụng thường xuyên, nhưng mỗi dependency thêm vào cũng tăng diện tích cần quản lý về tương thích, license và bảo mật.

### 3.2. Runtime

`runtime` dùng khi project không cần dependency để biên dịch mã nguồn chính, nhưng cần nó trong lúc ứng dụng chạy. Ví dụ một JDBC driver được nạp thông qua `DriverManager` hoặc cơ chế SPI.

```xml
<dependency>
  <groupId>org.postgresql</groupId>
  <artifactId>postgresql</artifactId>
  <version>42.7.3</version>
  <scope>runtime</scope>
</dependency>
```

Trong ứng dụng dùng JDBC API chuẩn, code có thể biên dịch mà không cần import class cụ thể của driver, nhưng lúc kết nối cơ sở dữ liệu cần driver thích hợp. Ngược lại, nếu mã nguồn **trực tiếp import** một class chỉ có trong thư viện đó thì không nên mặc định dùng `runtime`: Maven có thể báo thiếu class khi compile.

Đối với **thư viện đa năng** xuất bản lên Central, không nên ép mọi consumer nhận driver cho một tính năng tùy chọn; lúc đó có thể chọn module riêng hoặc `optional`. Quyết định scope phải phản ánh nhu cầu thật, không chỉ tên loại thư viện.

### 3.3. Provided

`provided` tương tự `compile` trong dự án hiện tại ở giai đoạn compile và test, nhưng giả định dependency sẽ được môi trường chạy cung cấp.

```xml
<dependency>
  <groupId>jakarta.servlet</groupId>
  <artifactId>jakarta.servlet-api</artifactId>
  <version>6.0.0</version>
  <scope>provided</scope>
</dependency>
```

Một servlet container phù hợp có thể cung cấp Servlet API ở runtime. Nếu chạy SDK trong ứng dụng Java thông thường không có servlet container, `provided` **không tự tạo thư viện còn thiếu**; ứng dụng có thể phải khai báo hoặc cung cấp thư viện tương ứng.

Sai lầm thường gặp là đặt `provided` chỉ để giảm kích thước gói phát hành, trong khi ứng dụng thực tế không có nguồn nào cung cấp dependency. Kết quả thường là `ClassNotFoundException` hoặc `NoClassDefFoundError` lúc chạy.

### 3.4. Test

`test` phục vụ unit test, integration test hoặc mã tại `src/test`:

```xml
<dependency>
  <groupId>org.junit.jupiter</groupId>
  <artifactId>junit-jupiter</artifactId>
  <version>5.10.2</version>
  <scope>test</scope>
</dependency>
```

Consumer của `report-sdk` không cần tự động tải JUnit chỉ vì SDK dùng JUnit để kiểm thử. Tuy nhiên nếu ứng dụng test trực tiếp một API từ JUnit, ứng dụng phải khai báo JUnit trong chính POM của mình.

### 3.5. System và import

`system` chỉ đến JAR ở một đường dẫn cục bộ qua `<systemPath>`. Maven không tải JAR đó từ Maven Central, khiến build phụ thuộc máy phát triển và khó tái lập trên CI. Các thư viện cần chia sẻ nên đặt ở repository nội bộ/phù hợp và dùng scope thông thường. Tránh dùng `system` trong POM chuẩn bị phát hành công khai.

`import` là trường hợp đặc biệt:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>dev.example</groupId>
      <artifactId>company-bom</artifactId>
      <version>3.0.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

`company-bom` trong ví dụ là tọa độ giả định. BOM đưa quy tắc quản lý dependency vào POM, không phải một JAR trực tiếp trên runtime classpath. `import` chỉ được áp dụng ở đúng vị trí `dependencyManagement` cùng `type=pom`.

## 4. Scope của dependency bắc cầu được tính như thế nào?

Giả sử ứng dụng A khai báo thư viện B, và B khai báo tiếp thư viện C. Scope cuối cùng của C ở A được tính theo scope mà A dùng cho B và scope mà B dùng cho C.

Bảng dưới đây tóm tắt quy tắc chuẩn của Maven cho các scope phổ biến. **Hàng** là scope của dependency B mà dự án A trực tiếp khai báo; **cột** là scope của C trong POM của B. Ô gạch ngang nghĩa là C không được đưa vào theo đường đó.

| B ở A \ C ở B | `compile` | `provided` | `runtime` | `test` |
| --- | --- | --- | --- | --- |
| `compile` | `compile` | — | `runtime` | — |
| `provided` | `provided` | — | `provided` | — |
| `runtime` | `runtime` | — | `runtime` | — |
| `test` | `test` | — | `test` | — |

Đọc ví dụ:

- **A → B (compile), B → C (compile):** A nhận C với scope `compile`.
- **A → B (compile), B → C (runtime):** A nhận C với scope `runtime`.
- **A → B (compile), B → C (provided):** A không nhận C theo nhánh B.
- **A → B (runtime), B → C (compile):** A nhận C với scope `runtime`.
- **A → B (test), B → C (compile):** A nhận C với scope `test`.

```mermaid
flowchart LR
    A["Ứng dụng A"] -->|"B: compile"| B["Thư viện B"]
    B -->|"C: runtime"| C["Thư viện C"]
    C --> R["Trong A: runtime"]
    B -.->|"D: provided — không truyền"| D["Thư viện D"]
```

**Điểm tinh tế:** “Provided không truyền” mô tả dependency được publisher đánh dấu `provided` và cách consumer nhận publisher. Trong bảng, nếu **A chủ động khai báo B với scope provided**, các dependency `compile` và `runtime` của B vẫn có thể xuất hiện ở A với scope `provided`. Hai nhận định nói về hai vị trí khác nhau trên đường đi, nên không mâu thuẫn.

Bảng cho phép dự đoán trước khi chạy Maven. Tuy nhiên dependency graph thực tế còn chịu tác động của `optional`, `exclusions`, mediation khi nhiều phiên bản cùng xuất hiện, BOM, profile và phiên bản cuối cùng được lựa chọn. Hãy xác minh bằng cây phụ thuộc thực tế của project.

## 5. Optional: chức năng chỉ cần với một số consumer

`<optional>true</optional>` được khai báo **trong POM của thư viện đang cần dependency**, với ý nghĩa: thư viện sử dụng dependency đó trong một số trường hợp, nhưng Maven không tự truyền dependency ấy sang các project phụ thuộc vào thư viện.

Giả sử `report-sdk` có hai đường xuất báo cáo:

- Xuất văn bản thuần: không cần thư viện JSON.
- Xuất JSON: cần `jackson-databind`.

Thay vì bắt mọi ứng dụng tải Jackson, SDK có thể khai báo:

```xml
<!-- Trong POM của report-sdk -->
<dependency>
  <groupId>com.fasterxml.jackson.core</groupId>
  <artifactId>jackson-databind</artifactId>
  <version>2.17.2</version>
  <optional>true</optional>
</dependency>
```

Khi **build chính `report-sdk`**, dependency này vẫn khả dụng theo scope `compile` mặc định. `optional=true` không làm Jackson biến mất khỏi quá trình compile, test hoặc runtime của chính SDK. Nó điều chỉnh việc **truyền dependency sang consumer**.

Ứng dụng consumer chỉ dùng tính năng văn bản:

```xml
<dependency>
  <groupId>dev.example</groupId>
  <artifactId>report-sdk</artifactId>
  <version>1.0.0</version>
</dependency>
```

Ở đây `dev.example:report-sdk:1.0.0` là artifact giả định, dùng để phân tích. Vì Jackson là optional trong POM SDK, nó không tự được kéo sang consumer chỉ qua nhánh `report-sdk`.

Ứng dụng **cần** tính năng JSON thì khai báo rõ:

```xml
<dependencies>
  <dependency>
    <groupId>dev.example</groupId>
    <artifactId>report-sdk</artifactId>
    <version>1.0.0</version>
  </dependency>

  <dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.17.2</version>
  </dependency>
</dependencies>
```

```mermaid
flowchart TD
    A["consumer ứng dụng"] --> S["report-sdk"]
    S -. "jackson-databind: optional=true<br/>không tự truyền" .-> J["jackson-databind"]
    A -->|"chủ động thêm khi cần JSON"| J
```

### 5.1. Ba điều không nên suy diễn từ optional

1. **Optional không tạo cơ chế tải dependency khi cần.** Maven không đợi đến khi phương thức JSON được gọi rồi mới tải thư viện. Nếu consumer cần tính năng đó, nó phải cung cấp dependency.
2. **Optional không bảo đảm artifact vắng mặt hoàn toàn.** Nếu consumer hoặc một thư viện khác khai báo Jackson theo đường khác, Jackson vẫn có thể xuất hiện trên classpath.
3. **Optional không bảo đảm API tương thích khi thiếu thư viện.** Nếu class public bắt buộc tham chiếu kiểu của Jackson, người dùng có thể gặp lỗi compile, linkage hoặc class loading khi không có Jackson, dù họ không dùng chức năng JSON. Thiết kế API phải tách rõ phần tùy chọn và tài liệu cần chỉ dẫn consumer.

Giải pháp thiết kế lâu dài đôi khi tốt hơn `optional`: chia thành `report-core`, `report-json` và `report-servlet`. Khi đó mỗi artifact có POM phản ánh chính xác trách nhiệm của module. Dùng optional khi việc tách module chưa phù hợp và có thể xác định ranh giới tính năng rõ ràng.

### 5.2. Truyền dẫn optional qua nhiều cấp

Giả sử:

```text
app
  -> report-sdk
       -> jackson-databind (optional=true)
```

Ứng dụng không nhận Jackson từ nhánh này. Nếu `app` lại phụ thuộc `other-sdk` mà `other-sdk` mang Jackson với `compile`, Jackson vẫn xuất hiện:

```text
app
  +- report-sdk
  |    \- jackson-databind (optional; không tự truyền)
  \- other-sdk
       \- jackson-databind (compile; có thể truyền)
```

Vì vậy “optional” là thông tin về **quan hệ cụ thể** trong POM của publisher; không phải lệnh cấm artifact trên toàn dự án.

## 6. Exclusions: loại một artifact trên nhánh phụ thuộc cụ thể

`<exclusions>` được viết **bên trong một `<dependency>`** để loại một artifact không mong muốn ra khỏi toàn bộ nhánh bắc cầu bên dưới dependency ấy.

Giả sử ứng dụng `billing-app` cần `legacy-client`. POM của `legacy-client` khai báo `transport-core`, và `transport-core` tiếp tục yêu cầu `obsolete-logging`. Đội phát triển xác nhận chức năng hiện tại không dùng `obsolete-logging` và có phương án thay thế phù hợp.

```text
billing-app
  \- legacy-client
       \- transport-core
            \- obsolete-logging   <-- cần loại khỏi nhánh legacy-client
```

Trong POM của **billing-app**:

```xml
<dependency>
  <groupId>dev.example</groupId>
  <artifactId>legacy-client</artifactId>
  <version>1.0.0</version>
  <exclusions>
    <exclusion>
      <groupId>dev.example</groupId>
      <artifactId>obsolete-logging</artifactId>
    </exclusion>
  </exclusions>
</dependency>
```

Các GAV `dev.example` trong tình huống này đều là giả định. Dù `obsolete-logging` nằm sâu dưới `transport-core`, exclusion vẫn gắn tại dependency **`legacy-client` mà billing-app trực tiếp khai báo**. Không cần sửa POM của `transport-core` hay yêu cầu publisher của `legacy-client` phát hành phiên bản mới chỉ để thực hiện exclusion cục bộ.

### 6.1. Vì sao exclusion không phải “loại trên toàn project”?

Giả sử ứng dụng có thêm một dependency `audit-client` và nhánh này cũng yêu cầu `obsolete-logging`:

```mermaid
flowchart TD
    A["billing-app"]
    B["legacy-client"]
    C["transport-core"]
    D["audit-client"]
    E["obsolete-logging"]
    A -->|"exclusion: obsolete-logging"| B
    B --> C
    C -. "nhánh bị chặn" .-> E
    A --> D
    D -->|"vẫn có đường khác"| E
```

Exclusion trên `legacy-client` không chặn đường đi qua `audit-client`. Vì Maven thiết kế exclusions theo từng dependency, để loại toàn bộ artifact cần tìm và xử lý **mọi nhánh mang nó vào**. Nếu yêu cầu chính sách là “không được có artifact này trong classpath”, có thể dùng thêm Maven Enforcer Plugin với quy tắc `bannedDependencies` để pipeline thất bại khi dependency bị cấm xuất hiện.

### 6.2. Khi nào nên và không nên dùng exclusions?

Exclusion hữu ích khi:

- Một thư viện mang theo dependency không được sử dụng trong kịch bản của ứng dụng.
- Một nhánh kéo theo artifact bị cấm bởi chính sách dự án.
- Một thư viện cũ mang dependency gây xung đột và ứng dụng đã có lựa chọn thay thế tương thích.
- Cần giảm phạm vi dependency không cần thiết và đã xác nhận bằng kiểm thử.

Không nên exclusion chỉ vì muốn cây ngắn hơn, hoặc khi chưa xác định SDK có dùng class của artifact bị bỏ hay không. Nếu runtime vẫn cần nó, lỗi có thể chỉ xuất hiện ở một code path ít được kiểm thử.

**Exclusion không chọn phiên bản thay thế.** Nếu mục tiêu là dùng `common-lib:2.0` thay cho `common-lib:1.0`, hãy kiểm tra mediation hoặc quản lý phiên bản. Sau khi exclusion một nhánh, có thể cần khai báo dependency thay thế rõ ràng và test tương thích. Chỉ loại bỏ artifact không tạo ra tính năng tương đương.

### 6.3. Hạn chế về cú pháp

Thông thường, exclusion chỉ định `groupId` và `artifactId`:

```xml
<exclusion>
  <groupId>dev.example</groupId>
  <artifactId>obsolete-logging</artifactId>
</exclusion>
```

Đừng coi `<exclusions>` là công cụ chọn một **phiên bản** cụ thể. Exclusion hướng đến artifact theo `groupId:artifactId` trong một nhánh; phiên bản nên được quản lý bởi cơ chế chọn phiên bản khác của Maven.

## 7. So sánh scope, optional và exclusions

| Cơ chế | Người khai báo | Mục đích chính | Phạm vi tác động | Câu hỏi cần trả lời |
| --- | --- | --- | --- | --- |
| `scope` | Project có dependency | Quy định classpath và truyền dẫn theo giai đoạn build | Quan hệ dependency; có ảnh hưởng qua graph | “Thư viện được dùng lúc compile, runtime hay test?” |
| `optional` | Chủ POM của thư viện có tính năng tùy chọn | Không tự chuyển dependency đó đến consumer | Quan hệ từ publisher đến dependency tùy chọn | “Mọi người dùng SDK có cần thư viện này không?” |
| `exclusions` | Project đang khai báo dependency mang nhánh không mong muốn | Chặn artifact trong nhánh bắc cầu cụ thể | Phần cây bên dưới cạnh khai báo exclusion | “Ai kéo artifact này vào và có thể bỏ nhánh ấy không?” |
| `dependencyManagement` | Project/parent/BOM | Quản lý phiên bản và một số metadata khi dependency xuất hiện | Quy tắc quản lý có hiệu lực trong project | “Khi dependency này được dùng, nên chọn cấu hình nào?” |

Một cách ghi nhớ bằng tình huống: `scope` là thời điểm/sân khấu sử dụng; `optional` là lựa chọn được publisher để lại cho consumer; `exclusions` là quyết định chặn một nhánh của consumer. Chúng có thể cùng xuất hiện nhưng không thay thế nhau.

## 8. Các cơ chế kết hợp trong một POM

Ví dụ sau là phần `<dependencies>` của thư viện giả định `dev.example:report-sdk:1.0.0`. Các artifact có group `dev.example` là giả định; các GAV khác dùng làm ví dụ, không phải đề xuất phiên bản mới nhất.

```xml
<dependencies>
  <!-- Bắt buộc cho lõi thư viện, truyền sang consumer -->
  <dependency>
    <groupId>org.slf4j</groupId>
    <artifactId>slf4j-api</artifactId>
    <version>2.0.13</version>
    <scope>compile</scope>
  </dependency>

  <!-- Chỉ cần cho tính năng xuất JSON -->
  <dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.17.2</version>
    <optional>true</optional>
  </dependency>

  <!-- Container cung cấp Servlet API -->
  <dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
  </dependency>

  <!-- Chỉ dùng cho unit test -->
  <dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.10.2</version>
    <scope>test</scope>
  </dependency>

  <!-- Adapter bên ngoài; loại một nhánh không được sử dụng -->
  <dependency>
    <groupId>dev.example</groupId>
    <artifactId>old-transport</artifactId>
    <version>1.2.0</version>
    <exclusions>
      <exclusion>
        <groupId>dev.example</groupId>
        <artifactId>obsolete-logging</artifactId>
      </exclusion>
    </exclusions>
  </dependency>
</dependencies>
```

Đây là **mẫu diễn giải metadata**, không phải một POM hoàn chỉnh có thể build ngay, do chứa các artifact giả định. Những lựa chọn scope/optional ở dự án thật phải căn cứ API và code cụ thể của thư viện.

Dự đoán trường hợp consumer khai báo `report-sdk` với scope mặc định:

| Artifact trong POM publisher | Có sẵn để publisher compile/test? | Consumer tự nhận qua `report-sdk`? |
| --- | --- | --- |
| `slf4j-api` — `compile` | Có | Thông thường có |
| `jackson-databind` — `compile`, `optional=true` | Có | Không từ nhánh này |
| `jakarta.servlet-api` — `provided` | Có khi compile/test | Không từ nhánh này |
| `junit-jupiter` — `test` | Có khi test | Không từ nhánh này |
| `old-transport` — `compile` | Có | Thông thường có, cùng các phụ thuộc bắc cầu còn hợp lệ |
| `obsolete-logging` — bị exclusion dưới `old-transport` | Không qua nhánh `old-transport` đã loại | Không qua nhánh ấy; có thể còn từ nhánh khác |

Không nên kết luận consumer **chỉ** có các artifact trên: consumer có thể tự khai báo thêm dependency hoặc nhận cùng artifact từ thư viện khác. Đây là dự đoán tác động của **một nhánh** POM, còn kết quả cuối cùng cần chạy Maven resolve.

## 9. Scope và optional khác dependencyManagement ở điểm nào?

`<dependencyManagement>` thường được dùng để thống nhất version của nhiều module hoặc định nghĩa các lựa chọn mặc định cho dependency. Một bản ghi tại đây **không tự thêm artifact vào tập phụ thuộc**.

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
      <version>2.0.13</version>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>org.slf4j</groupId>
    <artifactId>slf4j-api</artifactId>
  </dependency>
</dependencies>
```

Phần `<dependencies>` mới tạo quan hệ dependency trực tiếp; phiên bản được lấy từ dependency management đang có hiệu lực.

Nếu hai SDK yêu cầu cùng artifact nhưng các phiên bản khác nhau, Maven còn có quy tắc **nearest definition** để chọn phiên bản theo đường đi gần nhất; nếu bằng độ sâu, nhánh được khai báo trước thường thắng. Dependency management có thể áp dụng cấu hình được quản lý cho các dependency đã xuất hiện trong graph. Phân biệt:

- **Giải quyết phiên bản**: chọn artifact phiên bản nào khi có xung đột.
- **Giới hạn classpath/truyền dẫn**: scope.
- **Để consumer tự chọn tính năng**: optional.
- **Cắt một nhánh artifact không mong muốn**: exclusions.

Ngay cả khi đã chọn phiên bản bằng dependency management, vẫn phải kiểm tra binary compatibility. Metadata không chứng minh các thư viện thật sự chạy tương thích với nhau.

## 10. Kiểm tra thay đổi bằng Maven

Trước khi thay đổi POM, chạy lệnh trong thư mục dự án có `pom.xml` và ghi lại trạng thái ban đầu:

```bash
mvn -B dependency:tree
mvn -B help:effective-pom -Doutput=target/effective-pom.xml
```

Lệnh đầu hiển thị cây artifact Maven đã resolve; lệnh sau hiển thị POM sau khi kết hợp parent, profile và các quy tắc quản lý. Khi thay `scope`, `optional` hoặc `exclusions`, hai thông tin này bổ trợ cho nhau.

### 10.1. Xem đúng nhánh

Ví dụ cần tìm ai kéo Jackson:

```bash
mvn dependency:tree -Dincludes=com.fasterxml.jackson.core:jackson-databind
```

Nếu thư viện không xuất hiện, đừng kết luận nó không được dùng ở bất kỳ môi trường nào. Có thể dependency đã bị optional/exclusion, không hợp lệ trong scope đang resolve, nằm ở module khác, hoặc được tải riêng bởi plugin/build tool khác.

### 10.2. So sánh classpath theo scope

```bash
mvn dependency:tree -Dscope=compile
mvn dependency:tree -Dscope=runtime
mvn dependency:tree -Dscope=test
```

Đây là bộ lọc theo scope được yêu cầu bởi goal/plugin, không phải cam kết rằng mọi dòng trong đầu ra đều có đúng chữ `compile`, `runtime` hoặc `test`. Đặc biệt, runtime classpath có thể bao gồm cả các dependency compile phù hợp.

### 10.3. Kiểm tra trực tiếp và phụ thuộc bắc cầu

```bash
mvn dependency:analyze
```

`dependency:analyze` có thể cảnh báo dependency mà code sử dụng nhưng chưa khai báo trực tiếp, hoặc dependency đã khai báo nhưng công cụ không thấy dùng trong bytecode. Tuy nhiên reflection, SPI, annotation processing và một số cơ chế nạp động có thể khiến phân tích không đầy đủ. Không tự xóa dependency khi chỉ dựa trên kết quả “unused declared”.

### 10.4. Kiểm thử sau khi sửa metadata

```bash
mvn -B clean verify
```

Sau khi sửa POM thư viện, nên thực hiện thêm một consumer project sạch, khai báo đúng GAV của bản release thử nghiệm và chạy ít nhất một test thực sự gọi chức năng liên quan đến dependency. Một build thành công của riêng publisher chưa chứng minh consumer nhận đủ dependency.

Nếu đang thử bản chưa phát hành, có thể cài vào Maven local bằng `mvn install` và cho consumer test tham chiếu phiên bản snapshot/nội bộ phù hợp. Khi kiểm chứng bản **đã xuất bản lên Central**, nên thử trong môi trường không vô tình tái sử dụng bản artifact do mình vừa cài local.

## 11. Bài toán thực tế: thiếu thư viện khi triển khai

**Tình huống A — SDK chạy tại máy tác giả nhưng consumer lỗi ở JSON**

Tại máy tác giả, SDK có Jackson vì POM khai báo `optional=true`. Ứng dụng sử dụng SDK chỉ thêm `report-sdk`, sau đó gọi chức năng export JSON và gặp lỗi khi nạp class Jackson.

Phân tích: optional không truyền Jackson sang consumer. Consumer muốn dùng tính năng JSON cần khai báo Jackson hoặc dùng artifact `report-json` nếu SDK được chia module. Nhà phát hành phải ghi rõ dependency và phiên bản tương thích trong tài liệu tính năng.

**Tình huống B — Ứng dụng web chạy test được nhưng deploy lỗi Servlet API**

SDK dùng Servlet API scope `provided`. Bài kiểm thử tại máy phát triển có dependency, nhưng môi trường chạy mới không có servlet container/API phù hợp.

Phân tích: Maven làm đúng điều POM yêu cầu; quyết định “môi trường cung cấp dependency” sai với thực tế triển khai. Cần cung cấp đúng API ở runtime hoặc thiết kế lại scope/module phù hợp. Không chữa bằng cách đổi toàn bộ dependency sang `compile` nếu điều đó khiến người dùng servlet container bị xung đột API.

**Tình huống C — Exclusion làm mất lớp lúc chạy**

Ứng dụng exclusion `obsolete-logging` khỏi `legacy-client`, cây trở nên ngắn hơn và build compile vẫn qua, nhưng một code path của client gọi class trong artifact bị bỏ.

Phân tích: nhà phát triển đã cắt dependency mà code thực sự cần. Phải bỏ exclusion, nâng cấp client hoặc thêm thành phần thay thế có API/tương thích thích hợp, sau đó chạy integration tests.

**Tình huống D — Exclusion đã khai báo nhưng artifact vẫn còn**

Cây có thêm nhánh `audit-client → obsolete-logging`. Exclusion chỉ áp dụng cho nhánh `legacy-client`.

Phân tích: truy từng đường đi từ root; nếu chính sách bắt buộc artifact vắng mặt, phải xử lý tất cả nhánh liên quan và dùng kiểm tra CI để phát hiện tái xuất hiện.

## 12. Liên hệ với POM phát hành lên Maven Central

Khi upload một thư viện JVM lên Maven Central, POM được xuất bản cùng JAR. Consumer thường lấy **POM công bố** để biết phụ thuộc bắc cầu. Maven Central là kho phân phối artifact và metadata; nó không tự suy luận rằng thư viện nào nên là `optional` hoặc nên exclusion dependency nào.

Trước khi phát hành một phiên bản:

1. **Kiểm tra GAV và version.** POM đi cùng artifact phải mô tả đúng phiên bản đang phát hành.
2. **Xem dependency công khai.** Những thư viện publisher cần ở compile/runtime đã có scope thích hợp chưa? Có dependency nào vô tình truyền quá nhiều SDK/driver/framework đến consumer?
3. **Kiểm tra tính năng tùy chọn.** Nếu một dependency được đánh dấu optional, consumer không có nó vẫn sử dụng được phần lõi không? Tài liệu đã hướng dẫn rõ cách bật tính năng?
4. **Rà soát provided/test.** Có giả định sai về container hoặc đưa test framework vào runtime của người dùng không?
5. **Đánh giá exclusions.** Có đủ bằng chứng runtime cho việc bỏ artifact? Có đường đi khác vẫn kéo artifact đó không?
6. **Kiểm tra metadata khác.** POM chuẩn bị publish còn cần thông tin dự án, license, developer và SCM theo yêu cầu Maven Central; các trường này phục vụ truy xuất nguồn gốc và trách nhiệm publisher.
7. **Kiểm thử consumer.** Dựng một project khác chỉ dùng artifact + POM đã đóng gói, chạy các chức năng lõi và chức năng tùy chọn.
8. **Kiểm tra release thực tế.** Sau khi ký, upload và publish qua Central Publisher Portal, tải lại POM/JAR của đúng GAV từ repository công khai và chạy `dependency:tree` trong consumer sạch.

Ví dụ một thay đổi nhỏ từ `compile` sang `optional=true` có thể là **thay đổi hành vi ảnh hưởng tương thích**, dù API Java của SDK không đổi: consumer từng phụ thuộc vào dependency bắc cầu có thể ngừng build hoặc chạy. Cần xem xét chính sách phiên bản, thông báo thay đổi và kiểm thử trước khi phát hành.

Không chỉnh sửa âm thầm POM của một phiên bản release đã công bố. Nếu cần thay đổi scope/optional/exclusions sau khi phát hiện sai sót, sửa và phát hành **phiên bản mới** theo quy tắc bất biến của Maven Central.

## 13. Quy trình chọn cơ chế đúng cho một dependency

```mermaid
flowchart TD
    S["Xét một dependency trong POM"] --> Q1{"Code chính cần dùng trực tiếp?"}
    Q1 -->|"Chỉ cho test"| T["test"]
    Q1 -->|"Cần lúc compile"| Q2{"Runtime đã được container cung cấp?"}
    Q1 -->|"Chỉ cần lúc chạy"| R["runtime"]
    Q2 -->|"Có, bảo đảm"| P["provided"]
    Q2 -->|"Không"| C["compile"]
    C --> Q3{"Mọi consumer đều cần tính năng này?"}
    R --> Q3
    Q3 -->|"Không"| O["optional=true hoặc tách module"]
    Q3 -->|"Có"| N["Giữ truyền dẫn bình thường"]
    N --> Q4{"Nhánh bắc cầu mang artifact không mong muốn?"}
    O --> Q4
    Q4 -->|"Có, đã kiểm chứng an toàn"| E["exclusions trên dependency mang nhánh"]
    Q4 -->|"Không"| V["Kiểm tra tree, consumer, test"]
    E --> V
    T --> V
    P --> V
```

Sơ đồ chỉ là gợi ý ra quyết định. Có các trường hợp kết hợp, chẳng hạn dependency `runtime` cũng có thể `optional=true`, hoặc dependency `compile` mang `exclusions`. Quy tắc cuối cùng vẫn là phản ánh đúng cách code hoạt động và kỳ vọng của consumer.

## 14. Bài thực hành: dự đoán cây phụ thuộc trước khi chạy Maven

Dự án `warehouse-app` khai báo SDK giả định `dev.example:shipment-sdk:2.0.0` với scope `compile`. POM của SDK mô tả:

| Dependency trong SDK | Scope | Optional | Ghi chú |
| --- | --- | --- | --- |
| `common-model:1.4.0` | `compile` | false | API dùng cho lõi |
| `postgresql-driver:1.0.0` | `runtime` | false | Driver trong bài tập giả lập |
| `json-codec:2.0.0` | `compile` | true | Chỉ phục vụ xuất JSON |
| `servlet-api:6.0.0` | `provided` | false | Container cấp |
| `test-helpers:1.0.0` | `test` | false | Test của SDK |
| `legacy-bridge:3.0.0` | `compile` | false | Kéo theo `old-parser:0.9.0` |

`warehouse-app` thêm một exclusion `old-parser` vào dependency `shipment-sdk` và chưa khai báo JSON codec trực tiếp. Tất cả GAV trong bài tập này đều là giả lập.

**Câu hỏi:**

1. Những dependency nào có thể được truyền từ `shipment-sdk` sang `warehouse-app` nếu không xét các đường khác?
2. `json-codec` có được Maven tự thêm vào app theo nhánh này không? Nếu app cần export JSON thì cần làm gì?
3. `postgresql-driver` sẽ có scope nào trong `warehouse-app`?
4. Tại sao `servlet-api` và `test-helpers` không được truyền theo nhánh này?
5. Exclusion `old-parser` làm mất `legacy-bridge` hay chỉ chặn `old-parser`?
6. Nếu `audit-sdk` khác cũng cần `old-parser`, exclusion trên `shipment-sdk` đã loại hoàn toàn `old-parser` chưa?
7. Nếu `warehouse-app` sử dụng trực tiếp kiểu `common-model`, có nên khai báo dependency trực tiếp không?
8. Đề xuất hai lệnh Maven và một cách test để xác nhận giả thuyết.

**Đáp án tham khảo:**

| Câu | Phân tích |
| --- | --- |
| 1 | Theo nhánh này, `common-model` và `legacy-bridge` với `compile`, `postgresql-driver` với `runtime`; `old-parser` bị chặn theo exclusion. |
| 2 | Không. App phải tự khai báo `json-codec` (hoặc module tính năng phù hợp) khi dùng chức năng JSON. |
| 3 | `runtime`, vì `shipment-sdk` ở app là `compile` còn driver ở SDK là `runtime`. |
| 4 | `provided` và `test` của SDK không tự truyền khi app phụ thuộc SDK với `compile`. |
| 5 | Exclusion chỉ nhắm vào artifact `old-parser` trong toàn bộ nhánh bên dưới dependency khai báo, không tự loại `legacy-bridge`. |
| 6 | Chưa. Nếu nhánh `audit-sdk` vẫn mang `old-parser`, artifact có thể vẫn được resolve. |
| 7 | Nên khai báo trực tiếp nếu source của app import class từ `common-model`, để POM thể hiện đúng nhu cầu và giảm phụ thuộc tình cờ vào nhánh của SDK. |
| 8 | Dùng `mvn dependency:tree`, `mvn help:effective-pom`, sau đó chạy integration test trên các tính năng dùng model, driver và adapter liên quan. |

**Thực hành mở rộng:** Tạo hai module Maven nhỏ, `feature-lib` và `consumer-app`. Cho `feature-lib` có một dependency tùy chọn phục vụ tính năng phụ. Lần lượt chạy `mvn dependency:tree` khi `optional=false` và `optional=true`, rồi tự thêm dependency trong consumer. Quan sát sự thay đổi ở cây consumer và thử gọi tính năng khi thiếu artifact. Nếu dùng module nội bộ, cài bản thử vào local repository trước khi chạy consumer; không cần phát hành công khai chỉ để minh họa cơ chế.

## 15. Checklist khi review một POM

- [ ] Mỗi dependency có mục đích rõ ràng, đúng GAV và phiên bản cần thiết.
- [ ] Scope phản ánh chính xác compile/runtime/test và môi trường triển khai.
- [ ] Không đưa SDK/driver không bắt buộc vào classpath của mọi consumer.
- [ ] Dependency optional có tài liệu hướng dẫn cách consumer bật tính năng.
- [ ] Không có public API vô tình yêu cầu class của dependency optional mà chưa được mô tả.
- [ ] Mọi exclusion xác định được đường đưa artifact vào và đã được kiểm thử.
- [ ] Đã kiểm tra các đường khác còn kéo artifact bị exclusion.
- [ ] Đã so sánh cây resolved, effective POM và chạy kiểm thử sau sửa metadata.
- [ ] Đã thử một consumer độc lập trước khi chấp nhận bản phát hành.
- [ ] POM phát hành lên Maven Central phản ánh đúng hành vi mong muốn và có thông tin nguồn gốc dự án đầy đủ.

## 16. Tài liệu tham khảo

Các nguồn chính thức để kiểm tra cơ chế và cú pháp khi áp dụng trong Maven:

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): scope, bảng truyền dẫn, mediation, dependency management, optional và excluded dependencies.
- [Apache Maven — Optional Dependencies and Dependency Exclusions](https://maven.apache.org/guides/introduction/introduction-to-optional-and-excludes-dependencies.html): cách đánh dấu optional, exclusions theo nhánh và lý do không loại trên toàn POM.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): cú pháp khai báo `<dependencies>`, `<dependencyManagement>`, `<scope>`, `<optional>` và `<exclusions>`.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): cách xem kết quả Maven đã resolve và lọc dependency.
- [Apache Maven Enforcer — Banned Dependencies](https://maven.apache.org/enforcer/enforcer-rules/bannedDependencies.html): cấu hình chính sách chặn dependency.
- [Sonatype — Requirements for Publishing](https://central.sonatype.org/publish/requirements/): yêu cầu POM và artifact trước khi công bố trên Maven Central.

Các ví dụ mang namespace `dev.example` được dựng để phân tích hành vi Maven; chúng không phải thư viện đã được phát hành thật. Phiên bản của các thư viện công khai chỉ dùng để minh họa POM và cần được kiểm tra lại theo yêu cầu của dự án triển khai.
