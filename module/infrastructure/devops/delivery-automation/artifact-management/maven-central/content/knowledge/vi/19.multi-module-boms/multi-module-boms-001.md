# Xác định mô-đun nào được công khai và mô-đun nào chỉ phục vụ nội bộ

Một dự án Maven nhiều mô-đun có thể chứa thư viện API, implementation, adapter, BOM, test fixtures, ví dụ tích hợp và các module chỉ phục vụ build. Khi phát hành lên Maven Central, không phải mọi module trong reactor đều nên trở thành artifact công khai.

Ví dụ, dự án `order-platform` có các module `order-api`, `order-client`, `order-spring-adapter`, `internal-test-fixtures` và `integration-tests`. Ba module đầu có thể là thư viện mà consumer cần khai báo theo GAV. Hai module sau chỉ hỗ trợ kiểm thử và phát triển nội bộ. Nếu pipeline chạy `mvn deploy` trên toàn reactor mà không có ranh giới phát hành, nhóm có thể vô tình công bố cả test fixture, mã kiểm thử hoặc thành phần không có hợp đồng hỗ trợ cho người dùng.

Bài thuộc chương **Đa mô-đun và BOM**, tập trung vào cách phân loại module public/internal, xác định tập dependency mà consumer phải truy cập được, phân biệt aggregator với parent POM và BOM, rồi cấu hình reactor và release pipeline để chỉ công bố những tọa độ được chủ đích hỗ trợ.

## 1. Không đồng nhất module trong reactor với artifact cần công bố

Maven multi-module build thường có một POM gốc dùng để tổng hợp các module. POM này có thể khai báo danh sách `<modules>` để Maven biết những project thuộc cùng reactor:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>order-platform-build</artifactId>
    <version>2.1.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>order-api</module>
        <module>order-client</module>
        <module>order-spring-adapter</module>
        <module>internal-test-fixtures</module>
        <module>integration-tests</module>
    </modules>
</project>
~~~

`<modules>` có nghĩa là các project được tổng hợp vào reactor khi build từ POM gốc. Nó **không có nghĩa tất cả module phải được publish**.

Cần phân biệt ba quan hệ trong Maven:

| Cơ chế | Khai báo | Tác dụng | Có tự làm module thành public không? |
|---|---|---|---|
| Aggregation | `<modules>` | Gom project vào một reactor build | Không |
| Inheritance | `<parent>` | Kế thừa properties, dependencyManagement, pluginManagement và cấu hình | Không, nhưng parent có thể cần được publish để consumer resolve POM con |
| Dependency | `<dependencies>` | Khai báo module/artifact cần dùng | Có thể tạo yêu cầu phân phối nếu dependency nằm trong POM consumer-facing |

Một module có thể tham gia reactor chỉ để chạy integration test. Module đó vẫn cần build khi kiểm tra toàn dự án, nhưng không nhất thiết có GAV public.

### 1.1. Aggregator POM và parent POM có thể là hai vai trò riêng

Một POM vừa có `<modules>` vừa được các module con dùng trong `<parent>` đang làm cả hai vai trò: aggregator và parent.

Cách này tiện cho dự án nội bộ. Tuy nhiên, nếu POM được publish của `order-client` vẫn tham chiếu parent đó, consumer phải resolve được parent POM khi tải dependency. Nếu aggregator/parent không được công bố, consumer public có thể thất bại dù JAR chính đã tồn tại trên Central.

Có hai hướng thiết kế:

- Publish parent POM nếu public modules cần consumer kế thừa nó.
- Tách build aggregator nội bộ khỏi parent POM public, hoặc tạo consumer-facing POM đã loại bỏ quan hệ parent nội bộ bằng cơ chế phù hợp và kiểm tra POM cuối cùng.

Không nên chỉ nhìn thấy root POM có packaging `pom` rồi kết luận nó là BOM hoặc không cần phát hành. Phải xem các POM public có tham chiếu nó hay không.

## 2. Phân loại module theo người sử dụng và hợp đồng hỗ trợ

Bắt đầu bằng cách hỏi module tồn tại để giải quyết nhu cầu nào, ai cần nó và consumer có cần tải artifact đó hay không.

| Nhóm module | Ví dụ | Phân loại thường gặp | Lý do |
|---|---|---|---|
| Public API | `order-api` | Public | Consumer compile và tích hợp qua các kiểu/API công bố |
| Public client/library | `order-client` | Public | Consumer khai báo dependency để gọi dịch vụ |
| Public adapter | `order-spring-adapter` | Public nếu được hỗ trợ | Tích hợp với framework cụ thể, có version và tài liệu |
| Implementation module | `order-engine` | Tùy dependency contract | Có thể public nếu module khác hoặc consumer cần tải nó |
| Internal test fixtures | `internal-test-fixtures` | Internal | Chỉ chia sẻ helper, mock và fixture giữa test modules |
| Integration tests | `integration-tests` | Internal | Chạy kiểm thử, không phải thư viện runtime |
| Example application | `samples` | Thường internal hoặc repo riêng | Minh họa cách dùng, thường không cần dependency GAV public |
| Build tooling/conventions | Plugin hoặc module hỗ trợ build | Internal | Chỉ tham gia cấu hình và thực thi build |
| Aggregator POM | `order-platform-build` | Internal hoặc public parent | Chỉ publish nếu consumer cần kế thừa nó |
| BOM | `order-platform-bom` | Public nếu consumer dùng | Quản lý version cho các artifact public |

Phân loại trên là điểm khởi đầu, không phải quy tắc cứng. Một test-fixtures module có thể được phát hành nếu dự án chủ động cung cấp nó cho nhóm consumer khác, có API và chính sách tương thích rõ ràng. Ngược lại, một module có tên `api` chưa chắc nên publish nếu chỉ được dùng nội bộ.

### 2.1. Tiêu chí quyết định một module có nên public

Một module nên được xem xét phát hành nếu có các đặc điểm:

- Có nhóm consumer xác định và nhu cầu sử dụng độc lập.
- Có GAV ổn định, versioning và hợp đồng tương thích.
- Có POM, license, SCM và metadata phù hợp.
- Dependency runtime/compile của nó có thể được consumer resolve.
- Có kiểm thử, tài liệu và quy trình hỗ trợ tương xứng.
- Nhóm sẵn sàng duy trì module qua các release tiếp theo.

Module thường nên ở phạm vi internal nếu chỉ phục vụ build, test, fixture, migration nội bộ, demo hoặc implementation detail chưa có cam kết hỗ trợ. Không công bố chỉ vì module đã có JAR sau khi chạy package.

### 2.2. Ghi nhận quyết định trong release design

Với mỗi module, nên ghi nhận tối thiểu:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| GAV | Module được định danh bằng tọa độ nào? |
| Audience | Ai sẽ khai báo dependency này? |
| Public API | API nào được cam kết hỗ trợ? |
| Runtime dependencies | Consumer cần tải những artifact nào? |
| Parent/BOM | POM có phụ thuộc parent hoặc BOM nào? |
| Release cadence | Cùng version với platform hay độc lập? |
| Publication owner | Nhóm nào review và chịu trách nhiệm phát hành? |
| Status | Public, internal, deprecated hay chưa sẵn sàng? |

Bảng này có thể được dùng làm release manifest của nhóm. Mục tiêu là để quyết định publish có thể được review, kiểm tra và tái lập.

## 3. Xác định dependency closure của tập module public

Một module public không đứng độc lập nếu POM của nó khai báo dependency tới artifact khác. Khi consumer tải module đó, Maven phải phân giải các dependency cần thiết theo scope và metadata.

Ví dụ:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>order-api</artifactId>
        <version>2.1.0</version>
    </dependency>
    <dependency>
        <groupId>com.example.internal</groupId>
        <artifactId>order-runtime-core</artifactId>
        <version>2.1.0</version>
    </dependency>
</dependencies>
~~~

Nếu `order-client` là public nhưng POM consumer-facing tham chiếu `com.example.internal:order-runtime-core:2.1.0`, consumer cần resolve được artifact đó. Nếu module runtime này không được publish lên Central và cũng không nằm trong repository mà consumer có quyền truy cập, dependency resolution sẽ thất bại.

Vì vậy, phải xem **dependency closure**: tập hợp artifact mà consumer cần có để compile, test hoặc chạy module public theo hợp đồng đã công bố.

### 3.1. Dependency scope không tự biến artifact nội bộ thành public-safe

Một số scope có ý nghĩa khác nhau:

| Scope | Ý nghĩa với consumer | Cần kiểm tra |
|---|---|---|
| `compile` | Thường có trên compile classpath và được truyền theo dependency graph | Artifact phải resolve được từ repository consumer dùng |
| `runtime` | Cần khi chạy ứng dụng | Runtime dependency phải có thể tải |
| `provided` | Được môi trường hoặc ứng dụng cung cấp | Tài liệu phải nói rõ môi trường cung cấp và API không gây lỗi compile |
| `test` | Chỉ phục vụ test của project hiện tại | Không nên xuất hiện như dependency runtime của consumer |
| `optional` | Hạn chế việc truyền dependency tới consumer downstream | Không có nghĩa artifact được phép biến mất nếu người dùng tính năng đó cần nó |
| `system` | Tham chiếu file cục bộ theo đường dẫn | Không phù hợp cho thư viện public có thể tái lập |

Không dùng `optional` hoặc `provided` chỉ để che một dependency nội bộ chưa publish. Hãy xác định ai cung cấp class ở runtime và liệu API public có làm lộ kiểu dữ liệu từ module đó hay không.

### 3.2. Khi module nội bộ chỉ cần lúc build

Nếu module nội bộ chỉ cung cấp plugin, code generator, test fixture hoặc công cụ chạy ở build time, nó có thể không cần xuất hiện trong POM consumer-facing. Hãy kiểm tra nó đang được khai báo trong:

- `<build><plugins>` hoặc plugin dependencies;
- `<annotationProcessorPaths>`;
- test scope;
- task/goal chỉ chạy trong pipeline;
- cấu hình build nội bộ.

Đây là những quan hệ khác với dependency runtime của thư viện. Tuy vậy, plugin hoặc extension cần thiết để consumer build project cũng phải được xem xét riêng nếu POM public yêu cầu chúng.

### 3.3. Khi implementation nội bộ được đóng gói vào artifact public

Một số nhóm chọn shade/relocate implementation dependency vào JAR public để consumer không cần resolve một GAV nội bộ. Cách này có thể phù hợp khi implementation thực sự là chi tiết riêng, nhưng cần xử lý:

- license và nghĩa vụ phân phối của dependency;
- package relocation và xung đột class;
- service loader, reflection, resource và native library;
- POM cuối cùng có còn tham chiếu dependency nội bộ không;
- kích thước artifact và rủi ro cập nhật bảo mật.

Với Maven Shade Plugin, kiểm tra JAR sau shading và POM đã giảm dependency. Không chỉ dựa vào cấu hình plugin; phải kiểm tra artifact và POM thực tế được publish.

## 4. Public parent POM, internal aggregator và BOM là ba thứ khác nhau

Một dự án có thể có ba POM với mục đích riêng:

1. **Internal aggregator:** điều phối module trong reactor build.
2. **Public parent POM:** cung cấp cấu hình/properties mà POM public kế thừa và consumer cần resolve.
3. **Public BOM:** quản lý version của các dependency để consumer import.

Không gộp vai trò của chúng nếu làm vậy khiến consumer phải tải cấu hình build nội bộ hoặc vô tình công bố module không cần thiết.

### 4.1. Parent POM

Parent POM thường chứa properties, dependencyManagement, pluginManagement, license, SCM và thông tin chung. Nếu POM public được phát hành có đoạn:

~~~xml
<parent>
    <groupId>com.example.build</groupId>
    <artifactId>order-platform-parent</artifactId>
    <version>2.1.0</version>
</parent>
~~~

thì consumer Maven cần resolve được parent POM theo tọa độ đó. Nếu parent chỉ nằm trong repository nội bộ, consumer public có thể gặp lỗi không tìm thấy parent.

Có thể publish parent POM cùng release nếu nó là hợp đồng cấu hình public. Nếu không muốn public parent, cần tạo POM consumer-facing không phụ thuộc vào parent private, chẳng hạn dùng flattening đúng cách và xác minh output.

### 4.2. BOM

BOM (Bill of Materials) là một POM có `packaging` là `pom`, thường chứa `dependencyManagement` để quản lý version đồng bộ cho một nhóm thư viện.

Ví dụ BOM public:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>order-platform-bom</artifactId>
    <version>2.1.0</version>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.example</groupId>
                <artifactId>order-api</artifactId>
                <version>2.1.0</version>
            </dependency>
            <dependency>
                <groupId>com.example</groupId>
                <artifactId>order-client</artifactId>
                <version>2.1.0</version>
            </dependency>
            <dependency>
                <groupId>com.example</groupId>
                <artifactId>order-spring-adapter</artifactId>
                <version>2.1.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
~~~

BOM không chứa JAR của các module và không tự động đưa dependency vào classpath. Nó chỉ cung cấp version khi consumer khai báo dependency tương ứng.

Consumer import BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>order-platform-bom</artifactId>
            <version>2.1.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>order-client</artifactId>
    </dependency>
</dependencies>
~~~

Consumer vẫn phải khai báo dependency cần sử dụng. Việc import BOM không tự tải toàn bộ module được liệt kê trong `dependencyManagement`.

### 4.3. BOM chỉ nên quản lý tọa độ mà consumer có thể dùng

Không đưa module test fixture, integration test hoặc implementation private vào BOM public nếu consumer không được phép hoặc không cần dùng chúng. Nếu BOM quản lý version của một artifact nhưng artifact đó không được publish, consumer khai báo nó sẽ thất bại.

BOM có thể quản lý version cho artifact của nhóm khác nếu đó là lựa chọn tương thích có chủ đích. Tuy nhiên, BOM của platform nên có danh sách rõ ràng và không trộn tọa độ nội bộ chỉ vì chúng cùng xuất hiện trong reactor.

## 5. Ví dụ cấu trúc một dự án Maven nhiều mô-đun

Một cấu trúc có ranh giới phát hành rõ ràng có thể như sau:

~~~text
order-platform/
  pom.xml                       # internal build aggregator

  order-platform-parent/
    pom.xml                     # public parent POM, nếu consumer cần

  order-platform-bom/
    pom.xml                     # public BOM

  order-api/
    pom.xml                     # public library

  order-client/
    pom.xml                     # public library

  order-spring-adapter/
    pom.xml                     # public adapter

  internal-test-fixtures/
    pom.xml                     # internal test helper

  integration-tests/
    pom.xml                     # internal integration tests

  samples/
    pom.xml                     # example application, không publish mặc định
~~~

POM gốc chỉ điều phối build:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example.build</groupId>
    <artifactId>order-platform-build</artifactId>
    <version>2.1.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>order-platform-parent</module>
        <module>order-platform-bom</module>
        <module>order-api</module>
        <module>order-client</module>
        <module>order-spring-adapter</module>
        <module>internal-test-fixtures</module>
        <module>integration-tests</module>
        <module>samples</module>
    </modules>
</project>
~~~

Ví dụ này chỉ minh họa cấu trúc. Nếu các module public kế thừa `order-platform-parent`, parent POM cần được công bố và có thể resolve được. Root aggregator không cần công bố chỉ vì nó chứa `<modules>`, miễn là không có POM consumer-facing tham chiếu nó làm parent.

### 5.1. Danh sách public modules là một phần của release design

Với ví dụ trên, release manifest có thể xác định:

~~~text
Public:
  order-platform-parent
  order-platform-bom
  order-api
  order-client
  order-spring-adapter

Internal:
  order-platform-build
  internal-test-fixtures
  integration-tests
  samples
~~~

Đây là lựa chọn minh họa. Nếu samples được phân phối như project mẫu độc lập hoặc test fixtures được hỗ trợ cho consumer, nhóm có thể thay đổi phân loại sau khi xác định GAV, metadata, dependency và trách nhiệm bảo trì.

## 6. Chọn module trong Maven reactor

Maven hỗ trợ chọn project trong reactor bằng `-pl` (projects list). Có thể chọn theo đường dẫn module hoặc tọa độ `groupId:artifactId`.

Ví dụ build toàn bộ reactor:

~~~bash
mvn clean verify
~~~

Build một số module public và các module cần thiết để kiểm tra dependency:

~~~bash
mvn -pl :order-api,:order-client,:order-spring-adapter -am clean verify
~~~

`-am` (also-make) yêu cầu Maven thêm các project trong reactor mà những project đã chọn phụ thuộc vào. Điều này hữu ích cho verification vì module upstream cần được build cùng.

### 6.1. Không thêm `-am` một cách máy móc vào lệnh deploy

Khi dùng `deploy`, các project được chọn trong reactor sẽ đi qua lifecycle deploy. Nếu thêm `-am`, Maven có thể đưa cả module upstream vào danh sách project được thực thi. Nếu upstream là module nội bộ, nó có thể bị triển khai ngoài ý muốn tùy publisher/plugin đang dùng.

Một lệnh minh họa chọn rõ các module public:

~~~bash
mvn -pl :order-platform-parent,:order-platform-bom,:order-api,:order-client,:order-spring-adapter deploy
~~~

Lệnh này chỉ là mẫu lựa chọn module. Các dependency public cần thiết phải có trong danh sách hoặc đã được resolve từ repository/local repository theo cách phù hợp. Không dùng lệnh này như một bảo đảm rằng mọi dự án multi-module đều có thể deploy độc lập mà không cần kiểm tra reactor dependency.

Nếu module public phụ thuộc module khác trong cùng release, thường chọn cả hai module public trong một reactor invocation để Maven xử lý thứ tự. Nếu phụ thuộc đó không được chọn, Maven cần tìm được artifact phù hợp từ repository đã cấu hình.

### 6.2. Tách verification và publication

Một chiến lược rõ ràng là:

1. Chạy toàn bộ reactor tới `verify`, có thể dùng `-am` để build dependency modules.
2. Kiểm tra release manifest, POM consumer-facing và dependency closure.
3. Chạy publish với danh sách module public đã được review.
4. Xác nhận bundle chỉ chứa GAV đã định.
5. Kiểm tra consumer sau khi Portal công bố.

Ví dụ hai lệnh:

~~~bash
# Verification: build module public và upstream cần thiết trong reactor
mvn -pl :order-api,:order-client,:order-spring-adapter -am clean verify

# Publication: chỉ chọn danh sách module được phê duyệt
mvn -pl :order-platform-parent,:order-platform-bom,:order-api,:order-client,:order-spring-adapter deploy
~~~

Nếu Central Publishing Plugin tích hợp deploy lifecycle, hãy xác minh chính xác plugin sẽ xử lý những project nào trong lần gọi đó. Nếu dùng cơ chế skip của plugin, kiểm tra tài liệu đúng phiên bản; không giả định một thuộc tính skip của Maven Deploy Plugin cũng áp dụng cho Central Publishing Plugin.

### 6.3. Cẩn trọng với `maven.deploy.skip`

Maven Deploy Plugin có hỗ trợ cấu hình bỏ qua việc triển khai cho một project trong một số phiên bản. Tuy nhiên, dự án sử dụng Central Publishing Plugin có thể có cơ chế tích hợp và tham số riêng. Không dùng một property skip chung cho tất cả publisher nếu chưa xác minh plugin thực sự đọc property đó.

Cách an toàn là thử task trên staging/test namespace hoặc môi trường không có quyền publish production, xem log và bundle thực tế. Đảm bảo module internal không xuất hiện trong deployment trước khi chạy release thật.

## 7. Dependency public không được phụ thuộc vào GAV private không thể truy cập

Đây là kiểm tra quan trọng nhất khi phân loại public/internal.

Giả sử `order-client` có dependency compile/runtime tới `internal-test-fixtures`. Nếu POM phát hành giữ dependency này, consumer có thể cố tải fixture module. Nếu fixture không được công bố, consumer gặp lỗi resolution. Việc fixture mang tên internal không làm Maven bỏ qua nó.

Hãy xử lý theo bản chất dependency:

| Tình huống | Cách xử lý phù hợp |
|---|---|
| Dependency chỉ dùng trong test | Đặt scope `test`, kiểm tra POM public không truyền nó như runtime dependency |
| Công cụ chỉ dùng lúc build | Khai báo trong plugin/build configuration thay vì dependency runtime của thư viện |
| Implementation phải có khi chạy | Publish module đó hoặc đóng gói implementation vào artifact public theo chính sách phù hợp |
| Dependency chỉ phục vụ API tùy chọn | Thiết kế API và optional dependency rõ ràng; tài liệu yêu cầu người dùng tính năng đó khai báo dependency |
| Module là private nhưng consumer bắt buộc tải | Không thể giữ private trong khi vẫn mong consumer resolve; cần thay đổi kiến trúc hoặc phân phối |
| Dependency đến từ repository nội bộ | Loại bỏ khỏi POM public hoặc chuyển sang dependency public có thể truy cập |

### 7.1. API public có lộ kiểu dữ liệu của module internal không?

Ngay cả khi implementation được đóng gói, cần kiểm tra chữ ký API. Ví dụ:

~~~java
public interface OrderClient {
    InternalRequest submit(InternalCommand command);
}
~~~

Nếu `InternalRequest` và `InternalCommand` không có trong artifact public hoặc dependency mà consumer có thể resolve, consumer không thể compile hoặc dùng API một cách bình thường.

Hãy kiểm tra public method, constructor, generic type, annotation và exception có tham chiếu package nội bộ hay không. Nếu kiểu đó là một phần của contract, module chứa kiểu đó cần được công bố hoặc API phải được thiết kế lại.

### 7.2. Kiểm tra POM đã flatten/consumer-facing

POM source trong repository có thể khác POM được publish nếu dùng parent, property hoặc flatten plugin. Vì vậy, hãy kiểm tra file POM cuối cùng trong staging bundle hoặc local publication.

Tìm các dấu hiệu:

- dependency trỏ tới groupId nội bộ;
- parent POM không public;
- repository URL nội bộ;
- property chưa được resolve;
- `SNAPSHOT` hoặc version không tồn tại;
- `systemPath` hoặc file path;
- plugin/build metadata không cần cho consumer nhưng bị đưa vào POM.

Không chỉ kiểm tra source POM rồi kết luận POM public đã sạch.

## 8. Versioning và release cadence cho public modules

Có hai chiến lược phổ biến:

| Chiến lược | Cách làm | Khi phù hợp |
|---|---|---|
| Đồng bộ version | Các module public cùng release dùng một version, ví dụ 2.1.0 | Platform phát hành theo bộ, BOM quản lý đồng bộ |
| Version độc lập | Mỗi module tăng version riêng theo thay đổi | Module có API, consumer và cadence khác nhau |

Nếu dùng BOM, version đồng bộ giúp consumer dễ chọn một bộ module tương thích. Tuy nhiên, version chung không có nghĩa mọi module phải thay đổi nội dung trong mỗi release; nhóm có thể phát hành lại bộ version theo quy tắc đã công bố.

Nếu version độc lập, BOM cần cập nhật version cụ thể của từng module. Khi publish BOM mới, tất cả tọa độ mà BOM quản lý phải tồn tại và có thể resolve.

### 8.1. Không để BOM tham chiếu version chưa phát hành

Một release có thể thất bại nếu BOM `2.2.0` quản lý `order-client:2.2.0` nhưng module client chưa được công bố hoặc deployment bị FAILED.

Trước khi publish BOM:

1. Xác nhận release set và version từng module.
2. Kiểm tra các module được BOM quản lý đã có hoặc sẽ được công bố trong cùng deployment.
3. Xác minh thứ tự và tính nhất quán của bundle.
4. Sau publish, thử consumer import BOM và resolve các dependency được quản lý.

BOM chỉ là metadata quản lý version; nó không bảo đảm các artifact được BOM tham chiếu đã tồn tại.

## 9. Kiểm tra tập module public trước khi publish

Có thể dùng các công cụ Maven để rà soát reactor và dependency:

~~~bash
# Liệt kê project/module trong reactor
mvn help:effective-pom

# Kiểm tra dependency graph của một module
mvn -pl :order-client dependency:tree

# Kiểm tra POM hiệu lực của module public
mvn -pl :order-client help:effective-pom -Doutput=target/order-client-effective-pom.xml

# Build các module public và dependency upstream
mvn -pl :order-api,:order-client,:order-spring-adapter -am clean verify
~~~

Các lệnh trên là điểm bắt đầu. `help:effective-pom` cần được chạy trong đúng project context để đọc đúng POM. Với multi-module, có thể xuất effective POM cho từng module cần review; không dùng một output của root aggregator thay cho POM consumer-facing của mọi module.

### 9.1. Tạo allowlist artifact cho release

Trước khi gửi bundle, tạo danh sách GAV được phép công bố. Ví dụ:

| GAV | Loại | Public? | Có trong release bundle? |
|---|---|---:|---:|
| `com.example:order-platform-parent:2.1.0` | Parent POM | Có | Có |
| `com.example:order-platform-bom:2.1.0` | BOM | Có | Có |
| `com.example:order-api:2.1.0` | JAR | Có | Có |
| `com.example:order-client:2.1.0` | JAR | Có | Có |
| `com.example:order-spring-adapter:2.1.0` | JAR | Có | Có |
| `com.example.internal:internal-test-fixtures:2.1.0` | Test helper | Không | Không |
| `com.example.internal:integration-tests:2.1.0` | Test module | Không | Không |
| `com.example.samples:order-samples:2.1.0` | Sample | Không | Không |

Đây là dữ liệu minh họa. Hãy so sánh allowlist với deployment bundle thực tế. Nếu có GAV ngoài danh sách, dừng release để xác định module nào đã bị chọn nhầm.

### 9.2. Kiểm tra bằng consumer độc lập

Sau khi Portal xác nhận publish:

- Tạo consumer project nằm ngoài reactor.
- Import BOM nếu dự án cung cấp BOM.
- Khai báo từng public dependency cần thử.
- Chạy dependency tree và compile/test.
- Xác nhận không cần repository private hoặc module internal.
- Thử trên Maven local repository sạch để tránh artifact cài thủ công che giấu lỗi.

Consumer verification kiểm tra hợp đồng mà người dùng thực sự nhận được, thay vì chỉ kiểm tra build nội bộ thành công.

## 10. Những lỗi thường gặp khi phân loại module

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Central bundle chứa test fixture | Publish toàn bộ reactor mà không có allowlist | Chọn public modules và kiểm tra bundle |
| Consumer không resolve được parent POM | Public POM kế thừa parent nội bộ chưa publish | Publish parent public hoặc tạo POM consumer-facing phù hợp |
| Consumer tải JAR nhưng thiếu dependency | POM public tham chiếu module private | Publish dependency, thay đổi dependency scope/thiết kế hoặc đóng gói implementation |
| Import BOM thành công nhưng dependency không tải | BOM chỉ quản lý version, consumer chưa khai báo dependency hoặc artifact chưa publish | Kiểm tra BOM và release set |
| BOM quản lý tọa độ nội bộ | BOM được sinh từ toàn bộ reactor mà không lọc | Giữ BOM public chỉ quản lý artifact được hỗ trợ |
| `-am deploy` công bố module không mong muốn | Maven thêm upstream project vào reactor selection | Dùng `-am` cho verify; publish với danh sách đã review |
| Module public thiếu version dependency | DependencyManagement không được đưa vào POM consumer-facing | Kiểm tra effective POM và published POM |
| API public lộ class nội bộ | Contract API phụ thuộc package/module không public | Công bố module cần thiết hoặc thiết kế lại API |
| POM public trỏ repository nội bộ | Metadata kế thừa từ parent/build config nội bộ | Kiểm tra và làm sạch POM cuối cùng |

## 11. Quy trình release đề xuất

Một release pipeline nhiều mô-đun có thể theo thứ tự:

~~~mermaid
flowchart TD
    A["Phân loại module và dependency closure"] --> B["Review public release manifest"]
    B --> C["Build toàn reactor và chạy test"]
    C --> D["Kiểm tra POM consumer-facing"]
    D --> E["Chọn public GAV theo allowlist"]
    E --> F["Tạo bundle và ký artifact"]
    F --> G["Đối chiếu bundle với allowlist"]
    G --> H["Publish qua Central Portal"]
    H --> I["Consumer test độc lập"]
    I --> J["Lưu release record"]
~~~

Trước khi chạy publish, reviewer cần biết:

- Module nào được công bố và lý do.
- Module nào chỉ phục vụ build/test.
- Parent POM và BOM nào consumer cần.
- Dependency closure có đầy đủ trên repository public không.
- Tập GAV trong bundle có khớp allowlist không.
- Consumer độc lập có thể resolve các module public không.

Nếu một module internal trở thành public, xem đó là thay đổi sản phẩm: cần GAV, metadata, license, tài liệu, versioning và người sở hữu. Không chỉ bật publish task rồi đưa module lên Central.

## 12. Bài tập thực hành

Một dự án Maven có các module:

- `public-api`: định nghĩa interface và DTO cho consumer.
- `public-client`: implementation client, phụ thuộc `public-api`.
- `internal-transport`: xử lý HTTP, hiện được khai báo compile dependency của `public-client`.
- `test-fixtures`: helper cho unit test.
- `integration-tests`: chạy test với môi trường staging.
- `platform-bom`: quản lý version cho API và client.
- `build-parent`: parent POM chứa plugin và cấu hình chung.

Nhóm muốn chỉ công bố API, client và BOM. Hãy đánh giá:

1. Có thể bỏ `internal-transport` khỏi Central mà vẫn giữ dependency compile của `public-client` không?
2. Khi nào `build-parent` cũng cần được publish?
3. `test-fixtures` và `integration-tests` nên có trong BOM public không?
4. BOM có tự đưa `public-api` và `public-client` vào dependency graph của consumer không?
5. Khi dùng `mvn -pl :public-client -am deploy`, những module nào có thể bị đưa vào reactor execution?
6. Cần kiểm tra POM nào để biết consumer có bị phụ thuộc vào GAV nội bộ?
7. Release bundle cần được so sánh với danh sách nào trước khi upload?

**Gợi ý:** Dependency compile tới `internal-transport` khiến consumer cần resolve module đó nếu dependency còn trong POM public. Nhóm phải publish nó, thay đổi kiến trúc/đóng gói implementation hoặc thiết kế lại dependency. Parent cần public nếu POM consumer-facing kế thừa nó. Test fixtures và integration tests không thuộc BOM public nếu không phải sản phẩm hỗ trợ. BOM chỉ quản lý version, consumer vẫn khai báo dependency. `-am` có thể thêm upstream modules, nên dùng có chủ đích và kiểm tra bundle với allowlist GAV.

Một ranh giới phát hành tốt bắt đầu từ hợp đồng mà consumer nhận được: **module public phải có GAV ổn định và toàn bộ parent/dependency cần thiết phải resolve được; module chỉ phục vụ build/test được giữ ngoài tập công bố**. Phân biệt aggregator, parent và BOM, kiểm tra dependency closure, rồi đối chiếu deployment bundle với allowlist giúp dự án nhiều mô-đun phát hành đúng những thư viện mà nhóm cam kết hỗ trợ.

## Tài liệu tham khảo chính thức

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html) — lifecycle và phase thực thi.
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html) — aggregation, reactor và multi-module build.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html) — parent, modules, dependencies, dependencyManagement và packaging.
- [Apache Maven — Maven Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html) — dependency scopes, optional và dependency management.
- [Apache Maven — Maven CLI Reference](https://maven.apache.org/ref/current/maven-embedder/cli.html) — chọn project trong reactor bằng -pl, -am và các tùy chọn CLI.
- [Apache Maven Shade Plugin](https://maven.apache.org/plugins/maven-shade-plugin/) — đóng gói/relocate dependency và dependency-reduced POM.
