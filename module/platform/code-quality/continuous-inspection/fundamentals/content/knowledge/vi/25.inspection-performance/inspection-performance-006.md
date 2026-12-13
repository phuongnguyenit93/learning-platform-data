# Kiểm tra nhiều mô-đun mà không bỏ qua phụ thuộc xuyên mô-đun

Trong module **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, nhóm tích hợp đánh giá chất lượng mã vào commit, pull request (PR) và CI bằng rule, quality profile, quality gate cùng các chỉ số coverage, duplication và complexity. Với repository có nhiều mô-đun, tối ưu thời gian inspection thường bắt đầu bằng việc chỉ kiểm tra phần bị ảnh hưởng. Tuy nhiên, một thay đổi trong một mô-đun có thể làm hỏng mô-đun khác đang phụ thuộc vào nó. Nếu pipeline chỉ kiểm tra thư mục có thay đổi trực tiếp, nhóm có thể bỏ qua lỗi biên dịch, lỗi hợp đồng hoặc lỗi tích hợp ở downstream.

Muốn chọn lọc an toàn, cần hiểu ít nhất hai hướng quan hệ. **Dependency closure** gồm các mô-đun mà mô-đun thay đổi cần đến để build và kiểm tra. **Reverse dependency closure** gồm các mô-đun phụ thuộc vào mô-đun thay đổi và có thể bị ảnh hưởng. Hai tập này phục vụ hai mục tiêu khác nhau: dependency closure cung cấp đầu vào để build; reverse dependency closure giúp xác định consumer cần kiểm tra lại.

Ngoài dependency khai báo trong Gradle hoặc Maven, repository còn có phụ thuộc xuyên mô-đun qua API, schema, event, cấu hình, generated client, database migration và hợp đồng runtime. Các quan hệ này có thể không xuất hiện đầy đủ trong build graph. Do đó, chiến lược inspection phải kết hợp dependency graph, quy tắc tác động của file, test theo tầng và cơ chế fallback khi không xác định được phạm vi.

Bài học này trình bày cách xây dựng bản đồ phụ thuộc, xác định affected modules, chọn test và scan phù hợp, tối ưu Gradle/Maven và CI, tổng hợp report, đồng thời giữ các kiểm tra xuyên mô-đun cần thiết để không đánh đổi độ tin cậy lấy tốc độ.

## 1. Vì sao kiểm tra từng mô-đun độc lập là chưa đủ?

Một repository nhiều mô-đun thường được chia theo domain, layer, service hoặc khả năng triển khai. Ví dụ:

- **shared-contracts** định nghĩa DTO, event và API schema.
- **payment-domain** chứa quy tắc nghiệp vụ thanh toán.
- **payment-application** điều phối use case và phụ thuộc domain.
- **checkout-api** gọi payment application.
- **reporting-worker** tiêu thụ payment events.
- **integration-tests** xác minh luồng giữa nhiều mô-đun.

Nếu chỉ chạy test trong thư mục có thay đổi, một thay đổi contract có thể làm **checkout-api** hoặc **reporting-worker** không tương thích mà pipeline vẫn xanh. Lỗi có thể chỉ xuất hiện khi compile consumer, deserialize event hoặc chạy contract test.

### 1.1. Phụ thuộc trực tiếp và gián tiếp

Giả sử:

~~~text
shared-contracts
      |
      v
payment-domain
      |
      v
payment-application
      |
      +----------> checkout-api
      |
      +----------> reporting-worker
~~~

Nếu **payment-domain** thay đổi:
- **payment-domain** cần được build và test.
- **payment-application** là downstream consumer trực tiếp.
- **checkout-api** và **reporting-worker** có thể bị ảnh hưởng gián tiếp.
- Các integration test bao phủ luồng checkout hoặc event processing có thể cần chạy.

Kiểm tra riêng **payment-domain** không đủ để chứng minh các consumer vẫn tương thích.

### 1.2. Dependency graph có hướng

Có thể mô hình hóa quan hệ build bằng đồ thị có hướng. Nếu A phụ thuộc B, ta nói cạnh build đi từ A đến B theo quy ước “A cần B”. Khi B thay đổi, các mô-đun có đường đi phụ thuộc đến B là các consumer có thể bị ảnh hưởng.

Cần ghi rõ quy ước chiều cạnh trong tài liệu và công cụ. Một số sơ đồ vẽ mũi tên từ dependency đến consumer, một số vẽ từ consumer đến dependency. Nếu không thống nhất, thuật toán chọn affected modules có thể đảo chiều.

### 1.3. Kiểm tra module thay đổi chỉ là một phần của phạm vi

Một thay đổi có thể cần:
- Build các dependency để có class hoặc artifact đầu vào.
- Test module thay đổi.
- Build và test các consumer bị ảnh hưởng.
- Chạy contract hoặc integration test ở ranh giới mô-đun.
- Chạy phân tích chất lượng cho toàn project hoặc phạm vi phù hợp.
- Chạy full suite khi tác động không thể xác định an toàn.

Vì vậy, “chỉ chạy mô-đun thay đổi” là một tối ưu hóa có điều kiện, không phải nguyên tắc mặc định cho mọi thay đổi.

## 2. Phân biệt các loại quan hệ xuyên mô-đun

Build tool thường biết một phần quan hệ. Để chọn phạm vi inspection, cần nhận diện các dạng phụ thuộc khác nhau.

| Loại phụ thuộc | Ví dụ | Có thể xuất hiện trong build graph? | Kiểm tra phù hợp |
|---|---|---|---|
| Compile/build dependency | Module A dùng class từ B | Thường có | Compile và unit test consumer |
| Runtime dependency | Service A gọi service B | Có thể chỉ là dependency khai báo | Contract, integration hoặc smoke test |
| API/schema contract | DTO, OpenAPI, protobuf, GraphQL schema | Có thể có task generate nhưng không phải lúc nào cũng có | Compatibility và consumer tests |
| Event/message contract | Event producer và consumer dùng chung schema | Thường không đầy đủ | Schema compatibility và consumer contract |
| Database/schema dependency | Migration thay đổi bảng được nhiều service dùng | Có thể không có trong build graph | Migration validation và integration tests |
| Shared configuration | Feature flags, policy, YAML cấu hình | Thường không | Config validation và affected service tests |
| Generated code | Client được sinh từ schema | Có thể có task dependency | Regeneration, diff check và consumer compile |
| Build logic/plugin | Convention plugin hoặc version catalog | Có thể ảnh hưởng mọi module | Build/verification rộng hoặc toàn repository |
| Deployment/runtime topology | Nhiều service phối hợp khi triển khai | Hiếm khi đủ trong build graph | End-to-end hoặc environment tests |

### 2.1. Build dependency không bao phủ mọi runtime dependency

Hai service có thể giao tiếp qua HTTP nhưng không import chung thư viện. Build graph của repository có thể không thể hiện rằng thay đổi API ở service B ảnh hưởng service A.

Ngược lại, một module có thể phụ thuộc thư viện dùng chung lúc compile nhưng không được triển khai cùng service. Cần phân biệt dependency kỹ thuật với quan hệ vận hành.

### 2.2. Contract dependency cần được khai báo rõ

Với OpenAPI, protobuf, event schema hoặc database schema, nên duy trì quan hệ giữa:
- Nơi định nghĩa contract.
- Nơi sinh client hoặc model.
- Producer.
- Consumer.
- Phiên bản schema.
- Kiểm tra tương thích.

Nếu contract thay đổi, pipeline phải tìm cả consumer trực tiếp và consumer gián tiếp được quản lý qua registry hoặc manifest.

### 2.3. Phụ thuộc chưa biết phải dẫn đến phạm vi rộng hơn

Nếu pipeline không thể xác định quan hệ của một file hoặc một module, không nên mặc định nó không ảnh hưởng mô-đun nào. Có thể:
- Chạy toàn bộ kiểm tra liên quan.
- Dùng danh sách owner hoặc dependency manifest.
- Yêu cầu cập nhật bản đồ phụ thuộc.
- Chuyển sang full verification cho PR đó.

Không xác định được phạm vi là một trạng thái cần xử lý, không phải bằng chứng “không có tác động”.

## 3. Dependency closure và reverse dependency closure

Để chọn module an toàn, hãy tách hai phép truy vấn trên đồ thị.

### 3.1. Dependency closure: những gì module cần để build

Nếu module A phụ thuộc B và C, dependency closure của A bao gồm A, B và C (cùng các dependency bắc cầu cần thiết).

Tập này thường cần cho:
- Compile module A.
- Resolve classpath.
- Chạy unit test cần artifact từ dependency.
- Tạo report hoặc package A.

Build tool thường tự xây dựng dependency prerequisites khi task của module được gọi. Tuy nhiên, cần kiểm tra task graph thực tế, đặc biệt với generated source, composite build hoặc custom task.

### 3.2. Reverse dependency closure: những consumer cần kiểm tra lại

Nếu B thay đổi, reverse dependency closure gồm các mô-đun phụ thuộc trực tiếp hoặc gián tiếp vào B.

Tập này giúp tìm:
- Consumer cần compile lại.
- Test có thể bị ảnh hưởng bởi API thay đổi.
- Contract tests.
- Integration tests.
- Các module tạo artifact downstream.

Không phải consumer nào cũng cần chạy toàn bộ test suite. Có thể chọn mức kiểm tra dựa trên loại thay đổi, nhưng phải chứng minh consumer đã được kiểm tra ở mức phù hợp.

### 3.3. Ví dụ hai tập khác nhau

~~~text
       foundation
        /     \
       v       v
    catalog  identity
       |       |
       v       v
    checkout  admin-api
        \     /
         v   v
       order-service
~~~

Nếu **checkout** thay đổi:
- Dependency closure có thể gồm **catalog** và **foundation**.
- Reverse dependency closure có thể gồm **order-service**.
- **identity** hoặc **admin-api** có thể không bị ảnh hưởng nếu không có đường phụ thuộc.
- Contract hoặc integration test có thể mở rộng thêm phạm vi.

Nếu **foundation** thay đổi:
- Dependency closure của **foundation** có thể nhỏ.
- Reverse dependency closure có thể rất lớn vì nhiều module tiêu thụ nó.
- Có thể cần chạy phần lớn hoặc toàn bộ repository.

### 3.4. Không chỉ lấy consumer trực tiếp

Nếu B thay đổi, A phụ thuộc B và C phụ thuộc A, thì C có thể bị ảnh hưởng gián tiếp. Thuật toán phải tìm reverse transitive closure, không chỉ một cạnh trực tiếp.

Tuy vậy, phạm vi cần chạy vẫn phụ thuộc loại thay đổi. Một sửa đổi nội bộ không đổi API có thể cần compile/test consumer ở mức thấp hơn so với thay đổi public contract.

## 4. Xác định affected modules từ thay đổi Git

Bước đầu tiên của incremental inspection là lấy danh sách file thay đổi giữa revision của PR và base revision phù hợp.

### 4.1. Dùng merge base làm mốc so sánh

Với PR, so sánh với merge base của nhánh nguồn và nhánh đích thường phản ánh phần thay đổi của nhánh nguồn kể từ điểm tách chung.

Ví dụ lệnh Git:

~~~bash
git fetch origin main
BASE=$(git merge-base HEAD origin/main)
git diff --name-status "$BASE"...HEAD
~~~

Đây là ví dụ cho môi trường shell kiểu POSIX. Trong CI thực tế, cần bảo đảm fetch đủ lịch sử và đúng target branch. Nếu checkout shallow, merge base có thể không có sẵn.

Không nên dùng tên branch làm bằng chứng duy nhất. Branch có thể được cập nhật, đổi tên hoặc checkout ở trạng thái khác; commit SHA là định danh chính xác hơn.

### 4.2. Phải xử lý rename và delete

Danh sách thay đổi cần bao gồm:
- File mới.
- File sửa.
- File xóa.
- File đổi tên hoặc di chuyển.
- Thay đổi mode hoặc symlink nếu ảnh hưởng build.
- Submodule pointer thay đổi.

Nếu chỉ lấy tên file mới sau diff, một file bị xóa khỏi module A có thể không được dùng để tìm affected modules. Hãy đọc trạng thái diff và giữ cả old path lẫn new path khi xử lý rename.

### 4.3. Ánh xạ file vào module

Cần có quy tắc ánh xạ rõ:
- Source path của module.
- Test path.
- Build file và convention plugin.
- Generated source.
- API/schema.
- Shared config.
- Root-level files.
- Tệp nằm ngoài module nhưng ảnh hưởng nhiều module.

Có thể duy trì module manifest:

~~~yaml
modules:
  payment-domain:
    paths:
      - "payment-domain/src/**"
    build_file: "payment-domain/build.gradle.kts"
    depends_on:
      - "shared-contracts"
    consumers:
      - "payment-application"
  payment-application:
    paths:
      - "payment-application/src/**"
    build_file: "payment-application/build.gradle.kts"
    depends_on:
      - "payment-domain"
      - "shared-contracts"
    consumers:
      - "checkout-api"
      - "reporting-worker"
~~~

Đây là ví dụ khái niệm. Nên sinh manifest từ build graph khi có thể, rồi bổ sung các quan hệ runtime/contract không được build tool thể hiện.

### 4.4. Root-level files có thể ảnh hưởng toàn repository

Những thay đổi sau thường cần mở rộng phạm vi:
- settings.gradle hoặc settings.gradle.kts.
- Root build.gradle hoặc build.gradle.kts.
- Parent hoặc aggregator pom.xml.
- Version catalog.
- Maven parent/plugin management.
- Gradle convention plugin, buildSrc hoặc included build.
- Wrapper và toolchain config.
- CI workflow hoặc reusable pipeline.
- Scanner config, quality profile mapping hoặc source exclusions.
- Lockfiles, dependency constraints hoặc repository configuration.

Không nên ánh xạ các file này vào một module bất kỳ. Chúng có thể thay đổi cách mọi module được build hoặc phân tích.

## 5. Thuật toán chọn phạm vi inspection

Một quy trình thực tế có thể chia thành các bước:

1. Lấy base SHA và head SHA.
2. Liệt kê file thay đổi, bao gồm rename/delete.
3. Ánh xạ file vào module và loại phụ thuộc.
4. Tìm module thay đổi trực tiếp.
5. Tìm dependency closure cần để build.
6. Tìm reverse dependency closure cần kiểm tra consumer.
7. Thêm contract, integration và configuration checks liên quan.
8. Mở rộng phạm vi theo loại thay đổi.
9. Nếu graph hoặc mapping không đáng tin, chạy full verification.
10. Ghi lại module được chọn và lý do.

~~~mermaid
flowchart TD
    A["PR head SHA và base SHA"] --> B["Lấy danh sách file thay đổi"]
    B --> C["Ánh xạ file vào module / contract / build logic"]
    C --> D{"Mapping và graph đầy đủ?"}
    D -->|Không| Z["Full verification"]
    D -->|Có| E["Xác định module thay đổi"]
    E --> F["Tính dependency closure"]
    E --> G["Tính reverse dependency closure"]
    F --> H["Build prerequisites"]
    G --> I["Chọn consumer tests"]
    H --> J["Thêm contract và integration checks"]
    I --> J
    J --> K["Chạy module inspection"]
    K --> L["Tổng hợp report và Quality Gate"]
    L --> M["Publish phạm vi và bằng chứng"]
~~~

### 5.1. Chọn theo loại thay đổi

Không phải mọi thay đổi trong một module đều có cùng tác động.

| Loại thay đổi | Phạm vi gợi ý |
|---|---|
| Sửa private implementation, không đổi contract | Module thay đổi và test của module; consumer compile tùy mức rủi ro |
| Đổi public API hoặc type dùng chung | Module thay đổi, reverse consumers và contract tests |
| Đổi schema/event/protobuf/OpenAPI | Producer, generated clients, consumers và compatibility tests |
| Đổi database migration | Module migration, service dùng schema và integration tests liên quan |
| Đổi shared library | Reverse transitive consumers; có thể mở rộng full suite |
| Đổi build logic, plugin hoặc toolchain | Toàn bộ module chịu ảnh hưởng của build configuration |
| Đổi root scanner config hoặc quality profile mapping | Phạm vi analysis tương ứng, thường là toàn project |
| Đổi CI workflow hoặc required checks | Kiểm thử pipeline trên toàn bộ job/branch/event bị ảnh hưởng |

### 5.2. Thay đổi implementation vẫn có thể ảnh hưởng consumer

Một thay đổi private có thể làm thay đổi hành vi runtime mà không đổi API. Ví dụ, module tính thuế giữ nguyên method signature nhưng thay đổi rounding behavior. Consumer compile vẫn thành công, nhưng kết quả nghiệp vụ có thể thay đổi.

Vì vậy, việc giảm consumer testing cần dựa trên loại contract và rủi ro, không chỉ dựa trên việc API signature có đổi hay không.

### 5.3. Mở rộng phạm vi khi thay đổi graph

Nếu một PR thay đổi dependency declaration, version constraint hoặc module manifest, chính đồ thị đang dùng để chọn test cũng bị thay đổi. Trong trường hợp đó, nên chạy phạm vi rộng hơn hoặc xác minh graph mới bằng một bước độc lập trước khi tin kết quả selection.

## 6. Kiểm tra xuyên mô-đun theo nhiều tầng

Một chiến lược tốt không chạy mọi test ở mọi PR, nhưng cũng không chỉ chạy unit test trong module sửa đổi.

Có thể tổ chức các tầng:

| Tầng | Phạm vi | Mục tiêu |
|---|---|---|
| Module-local | Module thay đổi | Compile, unit test, lint, static analysis |
| Dependency build | Dependency prerequisites | Bảo đảm classpath và artifact đầu vào hợp lệ |
| Consumer validation | Reverse dependencies | Compile và test consumer bị ảnh hưởng |
| Contract tests | Producer/consumer contract | Kiểm tra tương thích API, event hoặc schema |
| Integration tests | Nhóm module liên quan | Kiểm tra luồng phối hợp |
| Full verification | Toàn repository hoặc project | Bảo đảm khi phạm vi chọn lọc không đủ tin cậy |

### 6.1. Module-local checks

Đây là tầng phản hồi nhanh:
- Compile module.
- Unit tests.
- Static analysis cho source của module.
- Coverage report của module.
- Kiểm tra rule và quality gate phù hợp.

Module-local pass chỉ chứng minh module đó trong điều kiện đã chạy. Nó không chứng minh consumer tương thích.

### 6.2. Consumer validation

Với các consumer bị ảnh hưởng, có thể chạy:
- Compile consumer.
- Test module consumer.
- Kiểm tra generated client.
- Kiểm tra serialization/deserialization.
- Contract tests.

Không nhất thiết chạy toàn bộ integration suite nếu một compile hoặc contract check đã đủ cho loại thay đổi; quyết định cần dựa trên rủi ro và độ bao phủ của test.

### 6.3. Contract tests

Contract tests xác minh producer và consumer hiểu cùng một hợp đồng. Ví dụ:
- Field bắt buộc trong REST response.
- Event schema compatibility.
- Message version.
- Enum value hoặc error code.
- Database view hoặc stored procedure contract.

Contract test đặc biệt hữu ích khi các mô-đun triển khai độc lập hoặc giao tiếp qua network mà build graph không thể hiện.

### 6.4. Integration tests

Integration tests xác minh nhiều mô-đun phối hợp trong một luồng. Nên chọn các test suite theo đường đi bị ảnh hưởng, ví dụ:
- Checkout gọi payment.
- Payment phát event.
- Reporting worker tiêu thụ event.
- Migration tạo schema mà service đọc.

Các suite cần có owner và mapping với module/contract để CI có thể chọn chính xác.

### 6.5. Full verification

Chạy full suite khi:
- Thay đổi root build logic hoặc toolchain.
- Dependency graph không thể dựng.
- Có file thay đổi ngoài mapping.
- Shared contract có nhiều consumer không được khai báo.
- Graph vừa bị thay đổi.
- Module bị xóa/đổi tên và mapping chưa cập nhật.
- Scanner hoặc test selection gặp lỗi.
- Thay đổi có rủi ro cao hoặc release policy yêu cầu.

Full verification có thể chạy trên PR đặc biệt, merge queue, nightly hoặc trước release.

## 7. Tích hợp với Gradle multi-project

Gradle tổ chức multi-project build bằng project hierarchy và task graph. Các project dependencies giúp Gradle biết task nào cần output của project khác. Tuy nhiên, task graph không tự quyết định mọi downstream test cần chạy khi dependency thay đổi.

### 7.1. Chọn task của module

Ví dụ:

~~~bash
./gradlew :payment-domain:check
~~~

Gradle sẽ lên lịch các task prerequisites cần cho task đã chọn theo dependency graph và cấu hình build. Điều này giúp build module mục tiêu cùng các dependency cần thiết.

Nhưng lệnh trên không mặc nhiên chạy test của mọi module phụ thuộc vào **payment-domain**. Nếu **checkout-api** tiêu thụ module đó, cần đưa task của consumer vào lựa chọn hoặc dùng một cơ chế affected-module selection.

### 7.2. Chạy cả consumer modules

Ví dụ giả định **payment-application** và **checkout-api** là các consumer bị ảnh hưởng:

~~~bash
./gradlew :payment-domain:check \
  :payment-application:check \
  :checkout-api:check
~~~

Gradle có thể tái sử dụng task output và dependency graph để tránh thực hiện lại công việc không cần thiết, nhưng phải xác minh task graph và cache behavior. Danh sách module phải đến từ impact analysis đáng tin cậy, không hardcode một cách tùy tiện trong mỗi workflow.

### 7.3. Phân biệt prerequisite và dependent

- **dependsOn** mô tả task hiện tại cần task khác để hoàn thành.
- Project dependency mô tả module cần output của module khác.
- Việc chạy task consumer có thể kéo theo compile dependency.
- Việc chạy task dependency không tự động kéo theo test của consumer.

Do đó, nếu module B thay đổi và A phụ thuộc B, việc chạy **:B:check** chưa chắc chạy **:A:test**. Hãy thêm task của A khi A là consumer cần xác minh.

### 7.4. Task avoidance và task graph

Gradle có thể tránh chạy task không cần thiết thông qua up-to-date checks, build cache và task avoidance. Điều này giúp giảm thời gian nhưng không thay thế impact analysis.

Một task bị **UP-TO-DATE** hoặc lấy output từ cache có thể vẫn có kết quả hợp lệ nếu input/output và cache key chính xác. Một task bị loại khỏi graph do selection sai thì không có bằng chứng kiểm tra.

Cần phân biệt:
- Task được chọn và thực thi.
- Task được chọn nhưng up-to-date.
- Task được chọn và lấy output từ cache.
- Task không được chọn.
- Task bị skipped do điều kiện.
- Task thất bại.

### 7.5. Convention plugin và build logic

Nếu thay đổi **buildSrc**, included build hoặc convention plugin, nhiều project có thể chịu ảnh hưởng dù source path không đổi. Những thay đổi này nên kích hoạt phạm vi kiểm tra rộng hơn, thường là tất cả project sử dụng plugin đó.

Nếu build logic có dependency graph riêng, cần tính impact từ plugin đến các project áp dụng nó.

### 7.6. Parallel execution

Gradle có thể chạy task song song khi task graph và cấu hình cho phép:

~~~bash
./gradlew --parallel --max-workers=4 :payment-domain:check :checkout-api:check
~~~

Số worker chỉ là ví dụ. Cần đo tài nguyên runner, memory, test isolation và mức tranh chấp. Parallel execution không nên được bật nếu task dùng chung file output hoặc môi trường không an toàn khi chạy đồng thời.

## 8. Tích hợp với Maven multi-module

Maven reactor quản lý thứ tự build các module trong một multi-module project dựa trên quan hệ giữa chúng.

### 8.1. Chọn module bằng -pl

Maven cho phép chọn project trong reactor bằng tùy chọn **-pl** (projects list). Ví dụ:

~~~bash
mvn -pl payment-domain verify
~~~

Lệnh này chọn module được chỉ định. Nếu module cần artifact từ các project khác trong reactor, có thể dùng **-am** để đưa các project cần thiết vào build.

### 8.2. Thêm dependency prerequisites với -am

~~~bash
mvn -pl payment-domain -am verify
~~~

**-am** (also make) yêu cầu Maven build các project trong reactor mà module được chọn cần đến. Điều này giúp giải quyết dependency đầu vào.

### 8.3. Thêm downstream consumers với -amd

~~~bash
mvn -pl payment-domain -amd verify
~~~

**-amd** (also make dependents) yêu cầu Maven đưa các project phụ thuộc vào project được chọn vào reactor build. Đây là hướng quan trọng khi thay đổi module được dùng bởi consumer.

Khi cần cả dependency prerequisites và downstream dependents, có thể kết hợp:

~~~bash
mvn -pl payment-domain -am -amd verify
~~~

Cần xác minh danh sách project thực tế trong reactor và effective POM, nhất là khi có dependency không được khai báo trực tiếp, profile theo môi trường hoặc module ngoài reactor. Các option này chỉ phản ánh quan hệ Maven reactor nhận biết; không tự phát hiện mọi runtime hoặc schema dependency.

### 8.4. Kiểm tra reactor selection

Dùng Maven log hoặc các tùy chọn hiển thị danh sách project để xác nhận:
- Module mục tiêu có được chọn.
- Dependency prerequisites có được đưa vào.
- Downstream consumers có được đưa vào khi cần.
- Module không liên quan có được loại hợp lý.
- Build order phù hợp với dependency.

Không nên tin rằng **-pl** cộng với **-am** đã kiểm tra downstream consumers. **-am** tập trung vào dependencies; cần xét **-amd** hoặc test selection riêng để kiểm tra consumers.

### 8.5. Parent POM và plugin management

Thay đổi parent POM, dependency management, plugin management hoặc profile dùng chung có thể ảnh hưởng nhiều module. Nếu parent POM là root configuration, nên chạy reactor verification rộng hơn. Nếu chỉ một plugin config được áp dụng cho một nhóm module, có thể chọn nhóm đó sau khi xác minh quan hệ.

## 9. Phụ thuộc xuyên mô-đun ngoài build graph

Build graph không phải bản đồ đầy đủ của hệ thống. Cần duy trì thêm các quan hệ contract và runtime.

### 9.1. API contract

Nếu module producer thay đổi REST API:
- Xác định schema hoặc OpenAPI artifact.
- Sinh client nếu có.
- Kiểm tra compile consumer.
- Chạy provider/consumer contract tests.
- Kiểm tra backward compatibility theo version policy.

Nếu thay đổi chỉ là documentation hoặc mô tả không ảnh hưởng contract, có thể dùng validation nhẹ hơn. Cần có diff semantic, không chỉ path filter.

### 9.2. Event và message schema

Nếu producer thay đổi event:
- Kiểm tra schema compatibility.
- Xác định consumer đang subscribe.
- Xác minh enum, required fields, default values và versioning.
- Chạy deserialization hoặc contract tests.
- Kiểm tra consumer xử lý event cũ và mới nếu cần backward compatibility.

Consumer có thể nằm ở repository khác; khi đó cần contract registry, consumer inventory hoặc pipeline liên repository.

### 9.3. Database schema và migration

Một migration có thể ảnh hưởng nhiều service dùng chung database. Phạm vi kiểm tra nên gồm:
- Migration validation.
- Schema compatibility.
- Các service đọc/ghi bảng thay đổi.
- Backward/forward compatibility trong quá trình deploy.
- Integration test hoặc migration test.

Không nên suy luận rằng migration chỉ thuộc module chứa file migration.

### 9.4. Shared configuration

Một thay đổi feature flag, YAML config, routing rule hoặc authorization policy có thể ảnh hưởng nhiều module. Nên duy trì danh sách consumer hoặc mapping từ config key đến service/module.

Nếu không có mapping, thay đổi config toàn cục nên kích hoạt validation rộng.

### 9.5. Generated code

Generated client hoặc model có thể được sinh từ schema. Cần xác định:
- Source of truth.
- Generator version.
- Task sinh code.
- Các module sử dụng generated output.
- Cách kiểm tra diff và reproducibility.

Khi schema thay đổi, chạy generation và consumer validation. Không chỉ kiểm tra thư mục generated output đã thay đổi hay chưa.

## 10. Tối ưu thời gian mà vẫn giữ độ bao phủ

Mục tiêu là giảm công việc không cần thiết nhưng vẫn chạy mọi kiểm tra liên quan. Có thể dùng nhiều kỹ thuật kết hợp.

### 10.1. Affected-module selection

Tính tập module bị ảnh hưởng từ Git diff và dependency graph. Selection phải có:
- Mapping file-to-module.
- Build dependency graph.
- Reverse dependency graph.
- Contract/runtime dependency metadata.
- Quy tắc root-level changes.
- Fallback khi mapping không đầy đủ.

### 10.2. Build cache và dependency cache

Cache có thể giảm thời gian compile và resolve dependencies. Tuy nhiên:
- Cache key phải bao gồm input ảnh hưởng kết quả.
- Không tái sử dụng report từ revision khác.
- Không bỏ qua test bắt buộc chỉ vì build output có cache.
- Phải bảo đảm cache không bị đầu độc giữa các nhánh hoặc trust boundary.
- Có thể vô hiệu cache khi toolchain hoặc plugin thay đổi.

Cache tối ưu công việc thực thi; nó không quyết định module nào cần kiểm tra.

### 10.3. Parallelism

Có thể chạy module độc lập song song nếu:
- Dependency graph cho phép.
- Test không tranh chấp tài nguyên dùng chung.
- Môi trường test tách biệt.
- Report output không ghi đè.
- Runner đủ CPU và memory.

Quá nhiều worker có thể làm test chậm hơn do contention hoặc gây flaky behavior. Hãy đo thời gian và tài nguyên thay vì chọn số worker tùy ý.

### 10.4. Test selection theo tầng

Chạy nhanh trước:
1. Compile và unit test module thay đổi.
2. Compile/test consumer bị ảnh hưởng.
3. Contract tests.
4. Integration tests liên quan.
5. Full suite theo policy hoặc lịch.

Nếu tầng sớm thất bại, có thể dừng một số tầng sau để tiết kiệm thời gian, nhưng vẫn giữ report cần thiết cho điều tra theo chính sách.

### 10.5. Chạy full suite theo lịch và trước release

Incremental PR checks không thay thế full regression. Nên có:
- Nightly full verification.
- Full scan theo lịch.
- Full suite trước release.
- Full suite sau thay đổi build logic hoặc dependency graph.
- Kiểm tra định kỳ độ chính xác của affected-module selection.

Nightly full run có thể phát hiện quan hệ bị bỏ sót trong incremental pipeline. Khi tìm thấy lỗi mà PR selection không chạy, cập nhật dependency map và selection rule.

## 11. Incremental inspection và giới hạn của nó

Incremental inspection chỉ phân tích một phần source hoặc module dựa trên thay đổi. Nó có thể giảm thời gian nhưng cần hiểu tác động đến metric và issue.

### 11.1. Source selection khác test selection

Test selection chọn test cần chạy. Source selection chọn mã scanner phân tích. Hai tập này có thể khác nhau.

Ví dụ, thay đổi module A:
- Test có thể cần chạy ở A và các consumer B/C.
- Static analysis có thể cần phân tích A và các module bị ảnh hưởng.
- Quality Gate project-level có thể yêu cầu toàn bộ project analysis để tính Overall metric chính xác.

Không nên mặc định chọn cùng một danh sách module cho test và scanner.

### 11.2. Overall metrics có thể cần full project scope

Một số metric như duplication tổng thể, issue inventory hoặc Overall coverage cần phạm vi đầy đủ để so sánh chính xác. Nếu scanner chỉ nhận một phần module, kết quả có thể không tương đương full analysis.

Nếu nền tảng hỗ trợ incremental analysis, cần đọc rõ metric nào được cập nhật và metric nào giữ từ analysis trước. Không được trình bày metric partial như metric toàn project.

### 11.3. New Code và PR analysis

PR analysis thường tập trung vào diff và New Code, nhưng vẫn cần đúng SCM history, target branch và metadata. Nếu checkout thiếu lịch sử hoặc baseline sai, New Code scope có thể bị nhận diện sai.

### 11.4. Khi incremental result không đáng tin

Chuyển sang full analysis nếu:
- Không xác định được module bị ảnh hưởng.
- Có thay đổi root configuration.
- Source scope thay đổi.
- Dependency graph không đầy đủ.
- Scanner không hỗ trợ partial scope.
- Có rename/delete phức tạp.
- Có generated source hoặc contract chưa được ánh xạ.
- Analysis trước đó không có dữ liệu đầy đủ.

## 12. Report và Quality Gate trong multi-module

Báo cáo multi-module cần phản ánh module đã được kiểm tra và module chưa được kiểm tra.

### 12.1. Ghi rõ phạm vi analysis

Mỗi report nên có:
- Project và branch.
- Commit SHA.
- Module được chọn.
- Module bị loại và lý do.
- Dependency graph/version.
- Source scope và exclusions.
- Test suites đã chạy.
- Analysis ID.
- Scanner và analyzer version.

### 12.2. Không tổng hợp partial report thành Overall

Nếu chỉ có report của A và B trong project A/B/C, không thể lấy metric của A/B để gọi là Overall project. Cần ghi Partial hoặc chỉ báo cáo ở phạm vi module.

### 12.3. Gate cấp module và gate cấp project

Có thể có:
- Module-local gate: kiểm tra điều kiện của từng module.
- Consumer/contract gate: kiểm tra tương thích giữa các module.
- Project gate: tổng hợp điều kiện trên phạm vi project.
- PR gate: đánh giá New Code của thay đổi.

Các gate cần được đặt tên và mô tả rõ. Module gate Passed không thay thế project gate nếu project policy yêu cầu tổng hợp.

### 12.4. Trạng thái module

Một báo cáo tổng hợp có thể dùng:
- Passed: module đã được kiểm tra đầy đủ và đạt.
- Failed: dữ liệu hợp lệ nhưng điều kiện không đạt.
- Pending: job hoặc analysis chưa hoàn tất.
- Missing: module bắt buộc chưa có kết quả.
- Skipped: module không được chạy theo điều kiện.
- Not applicable: có căn cứ policy xác nhận không áp dụng.
- Error: không thể đánh giá do lỗi công cụ/hạ tầng.

Không biến Missing hoặc Skipped thành Passed khi tạo project summary.

## 13. Ví dụ xuyên suốt: thay đổi shared-contracts

Một PR thay đổi field **refundReason** trong event **PaymentRefunded**. Repository có:
- **shared-contracts**: định nghĩa schema.
- **payment-service**: producer.
- **checkout-api**: consumer.
- **reporting-worker**: consumer.
- **analytics-pipeline**: consumer ở một repository khác.

### 13.1. Tập module cần xác định

Khi schema thay đổi:
- Build và test **shared-contracts**.
- Regenerate client/model nếu có.
- Build và test **payment-service**.
- Chạy contract test cho **checkout-api** và **reporting-worker**.
- Xác minh **analytics-pipeline** qua consumer inventory hoặc contract registry.
- Chạy integration tests cho event flow.
- Nếu schema compatibility rule bị vi phạm, Quality Gate phải Failed hoặc yêu cầu phê duyệt theo policy.

### 13.2. Vì sao chỉ chạy module schema là chưa đủ?

Schema module có thể compile và unit test thành công nhưng consumer vẫn không deserialize được event mới. Consumer có thể dùng enum exhaustiveness, required field hoặc validation logic khác nhau.

Do đó, producer-local success không chứng minh consumer compatibility.

### 13.3. Nếu consumer ngoài repository không thể chạy trong PR?

Có thể:
- Chạy consumer contract verification từ registry.
- Publish schema candidate và kích hoạt consumer verification.
- Yêu cầu consumer owner xác nhận tương thích.
- Chạy compatibility checker trên schema.
- Giữ release/deploy gate cho đến khi consumer status cần thiết có kết quả.

Không nên bỏ qua consumer ngoài repository chỉ vì nó không nằm trong reactor hiện tại.

## 14. Ví dụ thực hành với Gradle và Maven

### 14.1. Gradle: build module và consumer

Giả sử **:shared-contracts** được dùng bởi **:payment-service** và **:checkout-api**.

~~~bash
./gradlew :shared-contracts:check \
  :payment-service:check \
  :checkout-api:check
~~~

Gradle sẽ tính task prerequisites cho các task đã chọn. Danh sách consumer phải được lấy từ dependency/impact analysis. Nếu còn consumer runtime không thể suy ra từ Gradle project dependency, cần bổ sung contract/integration checks riêng.

Có thể xem task graph trước khi chạy:

~~~bash
./gradlew :shared-contracts:check \
  :payment-service:check \
  :checkout-api:check \
  --dry-run
~~~

### 14.2. Maven: build module, dependencies và dependents

Với Maven reactor:

~~~bash
mvn -pl shared-contracts -am -amd verify
~~~

- **-pl** chọn module mục tiêu.
- **-am** thêm các project mà module cần.
- **-amd** thêm các project phụ thuộc vào module đã chọn.

Cần xem reactor build order và log để xác nhận các consumer cần thiết thực sự có mặt. Các runtime consumer hoặc repository bên ngoài vẫn cần cơ chế riêng.

### 14.3. Pseudocode chọn affected modules

~~~python
changed_files = git_diff(base_sha, head_sha)

if touches_global_build_or_ci_config(changed_files):
    selected_modules = all_modules
else:
    changed_modules = map_files_to_modules(changed_files)
    if mapping_is_incomplete(changed_files):
        selected_modules = all_modules
    else:
        prerequisites = dependency_closure(changed_modules)
        consumers = reverse_transitive_closure(changed_modules)
        contract_checks = affected_contract_consumers(changed_files)
        selected_modules = (
            changed_modules
            | prerequisites
            | consumers
            | contract_checks
        )

run_required_checks(selected_modules)
publish_selection_manifest(selected_modules)
~~~

Đây là thuật toán khái niệm. Code thực tế cần xử lý file rename/delete, graph cycle, module alias, dependency version, path normalization và các dependency ngoài build graph.

## 15. Những sai lầm thường gặp

1. **Chỉ chạy module có file thay đổi:** bỏ qua consumer downstream.
2. **Chỉ dùng -am của Maven:** thêm dependency prerequisites nhưng không nhất thiết thêm dependents.
3. **Chỉ kiểm tra dependency trực tiếp:** bỏ sót consumer gián tiếp.
4. **Coi build graph là toàn bộ dependency graph:** bỏ sót API, event, schema, database và runtime coupling.
5. **Dùng path filter quá đơn giản:** không xét shared config và dependency.
6. **Bỏ qua rename/delete:** mapping module có thể sai.
7. **Không fallback khi mapping thiếu:** pipeline có thể bỏ qua module bị ảnh hưởng.
8. **Dùng module-local pass thay cho project gate:** kết luận quá rộng từ phạm vi hẹp.
9. **Tổng hợp partial report thành Overall:** metric không đại diện toàn project.
10. **Dùng cache thay cho test selection:** cache không xác định test nào cần chạy.
11. **Chạy parallel không kiểm soát:** tạo contention và flaky tests.
12. **Không kiểm tra consumer ngoài repository:** schema/API có thể phá hệ thống khác.
13. **Không cập nhật dependency map:** graph selection dần lỗi thời.
14. **Không chạy full suite định kỳ:** không phát hiện được blind spot của incremental strategy.
15. **Không công bố module đã chọn:** reviewer không thể biết kiểm tra nào đã chạy.

## 16. Checklist thiết kế multi-module inspection

Trước khi đưa selective inspection vào CI, hãy kiểm tra:

- [ ] Có danh sách module và source/build paths.
- [ ] Build dependency graph được tạo từ nguồn đáng tin cậy.
- [ ] Quy ước chiều cạnh dependency được ghi rõ.
- [ ] Có reverse dependency closure để tìm consumer.
- [ ] Có xử lý dependency bắc cầu.
- [ ] API, event, schema, database và config dependencies được ánh xạ.
- [ ] Root build logic và CI config changes kích hoạt phạm vi phù hợp.
- [ ] Git diff dùng đúng base/head SHA và xử lý rename/delete.
- [ ] File được ánh xạ vào module hoặc có fallback.
- [ ] Dependency prerequisites được build.
- [ ] Downstream consumers được compile/test theo mức rủi ro.
- [ ] Contract và integration tests được chọn theo affected paths.
- [ ] Maven reactor dùng đúng -am và -amd khi cần.
- [ ] Gradle task graph bao gồm consumer tasks cần thiết.
- [ ] Parallelism và cache không làm sai kết quả.
- [ ] Scanner scope được phân biệt với test selection.
- [ ] Partial analysis không được báo như Overall.
- [ ] Module Missing/Skipped không bị đổi thành Passed.
- [ ] Full verification có fallback cho thay đổi không xác định.
- [ ] Có nightly/full run để kiểm tra độ đúng của selection.
- [ ] Manifest ghi module đã chọn và lý do.
- [ ] Dependency map có owner và quy trình cập nhật.

## Kết luận

Kiểm tra nhiều mô-đun an toàn cần nhìn cả dependency prerequisites lẫn reverse consumers. Khi một mô-đun thay đổi, build tool có thể tự chuẩn bị dependency để biên dịch, nhưng không nhất thiết tự chạy test của mọi consumer bị ảnh hưởng. Build graph cũng không bao phủ đầy đủ API, event, database schema, configuration và runtime dependency. Pipeline nên lấy Git diff theo đúng revision, ánh xạ file vào module, tính dependency closure và reverse transitive closure, bổ sung contract/integration tests, rồi mở rộng sang full verification khi graph hoặc mapping không đáng tin. Gradle và Maven cung cấp cơ chế chọn task/module, nhưng selection phải được xác minh bằng task graph hoặc reactor log. Khi báo cáo công khai module nào đã chạy, phân biệt Partial/Missing/Skipped với Passed, và kiểm tra full suite định kỳ, nhóm có thể giảm thời gian CI mà vẫn giữ được kiểm soát chất lượng xuyên mô-đun.
