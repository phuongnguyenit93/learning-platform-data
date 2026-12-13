# Tái sử dụng cache nhưng giữ tính đúng đắn của kết quả

Cache giúp pipeline CI giảm thời gian tải dependency, biên dịch và phân tích mã bằng cách tái sử dụng dữ liệu đã tạo ở lần chạy trước. Khi cache được thiết kế đúng, một commit mới chỉ phải xử lý phần đầu vào thực sự thay đổi. Tuy nhiên, cache cũng có thể làm kết quả sai nếu hệ thống dùng lại output được tạo từ source, dependency, toolchain hoặc cấu hình khác. Một pipeline chạy nhanh nhưng dùng coverage report cũ, class files không khớp commit hoặc findings từ một lần phân tích khác sẽ đưa ra quyết định Quality Gate không đáng tin cậy.

Nguyên tắc cốt lõi là **cache chỉ là cơ chế tăng tốc; tính đúng đắn phải được bảo đảm bằng việc xác định đầy đủ đầu vào, kiểm tra tính toàn vẹn và xác nhận kết quả thuộc đúng snapshot**. Cache miss phải làm pipeline chạy theo đường bình thường. Cache hit chỉ được chấp nhận khi khóa cache đại diện cho toàn bộ yếu tố có thể ảnh hưởng tới output và công cụ hỗ trợ tái sử dụng an toàn.

## Cache dùng để làm gì trong pipeline kiểm tra chất lượng?

Cache lưu dữ liệu có thể tái sử dụng giữa các lần chạy. Tùy công cụ, dữ liệu đó có thể là file tải về, output build, kết quả task hoặc dữ liệu trung gian của analyzer.

| Loại cache | Dữ liệu thường lưu | Lợi ích | Rủi ro nếu tái sử dụng sai |
|---|---|---|---|
| **Dependency/download cache** | Package đã tải, Maven artifacts, Gradle modules, npm/pnpm store. | Giảm thời gian tải dependency. | Dùng package sai version, artifact bị thay đổi hoặc cache bị đầu độc. |
| **Build/task cache** | Class files, generated output, bundle hoặc output của task. | Tránh thực hiện lại task có cùng đầu vào. | Output cũ nếu thiếu input trong cache key hoặc task có tác dụng phụ không được khai báo. |
| **Compiler cache** | Kết quả biên dịch hoặc dữ liệu trung gian. | Tăng tốc compile khi source và toolchain không đổi. | Dùng output không tương thích với compiler, flags hoặc platform. |
| **Test result cache** | Kết quả và output của test task. | Tránh chạy lại test có đầu vào xác định. | Bỏ qua test cần chạy lại vì phụ thuộc bên ngoài, thời gian, trạng thái hoặc dữ liệu dùng chung. |
| **Scanner/analyzer cache** | Plugin, rule package, dữ liệu phân tích tăng dần hoặc file trung gian. | Giảm tải công cụ và thời gian phân tích. | Findings hoặc metric không phản ánh source, rule/profile hay baseline hiện tại. |
| **Container layer cache** | Các layer được tạo từ lệnh build image. | Tránh cài lại package và build lại layer không đổi. | Layer cũ được dùng khi lệnh build phụ thuộc đầu vào chưa khai báo hoặc tag image di động. |

Không phải mọi loại cache đều có cùng yêu cầu. Cache package thường có thể dùng lại giữa nhiều commit vì package manager vẫn kiểm tra dependency graph và tải phần còn thiếu. Cache output build hoặc test cần khóa chính xác hơn vì nó có thể thay thế công việc vốn phải chạy trên source hiện tại.

## Phân biệt cache với artifact

Cache và artifact có thể cùng chứa file, nhưng mục đích khác nhau:

- **Cache** là dữ liệu tạm để giảm công việc lặp lại. Có thể bị xóa, hết hạn hoặc tái tạo bất cứ lúc nào. Pipeline phải chạy đúng khi cache không tồn tại.
- **Artifact** là output của một lần chạy cụ thể, cần được truy vết theo commit, run ID và cấu hình. Artifact có thể được chuyển qua test, scan, publish hoặc deploy.

Ví dụ, thư viện đã tải trong `~/.m2/repository` là dependency cache. JAR được build từ commit `abc123` và dùng để kiểm thử là artifact của run đó. Không nên dùng một file `app.jar` trong cache chung làm artifact phát hành nếu không xác minh nguồn tạo, digest và commit tương ứng.

Cache không nên là nguồn sự thật cho coverage, test result cuối cùng, trạng thái Quality Gate hoặc artifact phát hành. Các kết quả này cần có định danh và bằng chứng riêng. Nếu một công cụ hỗ trợ cache kết quả task, vẫn phải lưu trạng thái cho biết task được thực thi hay lấy output từ cache và vì sao output đó hợp lệ.

## Cache key quyết định tính đúng đắn

Cache key là định danh dùng để xác định dữ liệu có thể tái sử dụng. Nếu hai lần chạy có cùng key nhưng đầu vào thực tế khác nhau, hệ thống có thể trả về output sai. Đây là lỗi cache correctness.

Một cache key tốt cần bao gồm mọi yếu tố có thể làm thay đổi dữ liệu được lưu. Các thành phần thường cần cân nhắc:

- Hệ điều hành và kiến trúc CPU nếu output phụ thuộc platform.
- Phiên bản JDK/compiler/runtime và vendor khi có ảnh hưởng.
- Phiên bản Maven/Gradle, plugin, package manager hoặc scanner.
- Manifest và lockfile của dependency.
- Compiler flags, build arguments và cấu hình task.
- Source files, generated sources, schema và template liên quan.
- Biến môi trường, locale hoặc tham số có ảnh hưởng tới output.
- Phiên bản rule, Quality Profile, analyzer và cấu hình include/exclude.
- Loại test, shard ID hoặc test input nếu cache kết quả test.

Không phải cache nào cũng cần toàn bộ các trường trên. Cache package tải về có thể chỉ cần OS/package manager/lockfile. Cache output biên dịch cần thêm source, compiler, flags, dependency classpath và generated input. Hãy thiết kế key theo loại dữ liệu, không dùng một key chung cho tất cả cache.

### Khóa cache nên phản ánh nội dung đầu vào

Một cách phổ biến là dùng hash của manifest hoặc lockfile thay vì chỉ dựa vào tên nhánh. Tên nhánh có thể giữ nguyên trong khi dependency thay đổi; ngược lại, nhiều nhánh có thể dùng cùng dependency graph và tái sử dụng package cache.

Ví dụ, cache Maven dependency có thể dùng OS, JDK và hash của các POM làm key. Cache build output cần thêm những đầu vào khác như source, compiler options và plugin. Một key quá rộng có thể tăng cache hit nhưng làm giảm độ tin cậy; một key quá hẹp làm giảm khả năng tái sử dụng nhưng thường an toàn hơn về correctness.

Không dùng commit SHA làm thành phần duy nhất cho mọi cache. Cách đó có thể an toàn nhưng làm cache dependency bị phân mảnh vì mỗi commit tạo một key mới. Ngược lại, chỉ dùng branch name thường quá rộng cho output build/test. Hãy chọn key phản ánh đúng nội dung cần tái sử dụng.

## Tạo cache key theo từng loại dữ liệu

### Dependency cache

Với dependency cache, key thường cần phản ánh:

- OS/architecture nếu package có native binary.
- Phiên bản package manager hoặc build tool.
- Manifest/lockfile và repository configuration.
- Runtime/toolchain nếu resolver chọn artifact theo runtime.
- Phiên bản schema của chính sách cache.

Ví dụ GitHub Actions cho Maven:

```yaml
steps:
  - name: Cache Maven dependencies
    uses: actions/cache@v4
    with:
      path: ~/.m2/repository
      key: ${{ runner.os }}-jdk17-maven-v1-${{ hashFiles('**/pom.xml') }}
      restore-keys: |
        ${{ runner.os }}-jdk17-maven-v1-
```

Đây là ví dụ minh họa. Trong môi trường yêu cầu kiểm soát chặt, hãy pin action theo full commit SHA đã xác minh thay vì chỉ dùng tag phiên bản. Nếu project có parent POM, Maven settings, profile hoặc file quản lý version nằm ngoài `pom.xml`, hãy đưa chúng vào hash hoặc dùng lock/verification phù hợp.

`restore-keys` có thể khôi phục cache dependency gần nhất khi key chính thay đổi. Package manager vẫn phải giải quyết dependency theo manifest hiện tại, tải phần thiếu và xác minh artifact theo cơ chế của nó. Không dùng fallback key rộng này để khôi phục class files, test reports hoặc kết quả Quality Gate.

### Build cache

Build cache lưu output của task khi các input được khai báo đầy đủ và không đổi. Đối với task compile, input có thể gồm source, compiler, compiler options, classpath, annotation processor, generated source và cấu hình build.

Gradle hỗ trợ build cache cho các task được đánh dấu cacheable và có mô hình input/output phù hợp. Có thể bật build cache trong `gradle.properties`:

```properties
org.gradle.caching=true
```

Thiết lập này chỉ bật cơ chế build cache. Nó không tự làm mọi task an toàn để cache. Task tùy chỉnh phải khai báo input/output đúng, không phụ thuộc trạng thái ngoài chưa được mô hình hóa và không tạo tác dụng phụ cần thực thi ở mỗi lần chạy.

Với Maven, local repository chủ yếu lưu dependency đã tải. Không nên cache toàn bộ thư mục `target` như một cách thay thế build sạch nếu chưa có cơ chế xác định đầy đủ input/output. Output Maven có thể phụ thuộc plugin, profile, generated sources, môi trường và trạng thái task trước đó.

### Test result cache

Cache test result chỉ an toàn khi kết quả test phụ thuộc hoàn toàn vào các input đã được khai báo và test không có tác dụng phụ cần lặp lại. Các test dùng database dùng chung, thời gian hiện tại, random seed không cố định, network, dịch vụ bên ngoài hoặc trạng thái môi trường thường không phù hợp để tái sử dụng kết quả một cách ngây thơ.

Trước khi bật test caching, cần trả lời:

- Test có deterministic với cùng input không?
- Có phụ thuộc biến môi trường, timezone, locale, clock hoặc random không?
- Có gọi dịch vụ ngoài, database hoặc queue không?
- Có ghi dữ liệu hoặc thay đổi trạng thái cần được thực hiện ở mỗi run không?
- Mọi fixture, test resource, dependency và config có nằm trong input key không?
- Chính sách có yêu cầu test phải thực thi trên từng PR hoặc từng release không?

Nếu không thể chứng minh tính tái lập, hãy chạy test lại. Có thể cache dependency test và build output nhưng vẫn thực thi test. Với integration test hoặc kiểm thử bảo mật quan trọng, việc chạy thực tế thường có giá trị cao hơn phần thời gian tiết kiệm.

### Scanner/analyzer cache

Scanner có thể cache plugin, analyzer package, dữ liệu trung gian hoặc trạng thái phân tích tăng dần. Cần phân biệt cache tải công cụ với cache kết quả phân tích.

- Cache tải plugin có thể dùng lại nếu phiên bản scanner/plugin được pin và tính toàn vẹn được kiểm tra.
- Cache dữ liệu trung gian chỉ nên dùng theo cơ chế được scanner hỗ trợ.
- Kết quả findings/metrics phải gắn với đúng project, branch, commit, rule/profile và new-code reference.
- Không dùng report của commit trước để thay cho phân tích commit hiện tại chỉ vì branch name giống nhau.
- Khi scanner hoặc rule/profile thay đổi, cần làm mới cache liên quan hoặc chạy theo quy trình invalidation của công cụ.

Nếu công cụ có incremental analysis, hãy theo hướng dẫn chính thức về phạm vi cache và cách fallback. Không tự copy thư mục dữ liệu nội bộ của scanner giữa các phiên bản hoặc project nếu chưa biết cấu trúc và tương thích của nó.

## Xác định đầy đủ input/output của task

Cache correctness phụ thuộc việc khai báo chính xác input và output. Nếu một input có thể ảnh hưởng kết quả nhưng không nằm trong key hoặc metadata của task, hệ thống có thể trả cache hit sai.

Ví dụ task compile có thể phụ thuộc:

- Source Java và generated source.
- JDK/compiler version và `--release`.
- Compiler arguments, annotation processor và plugin.
- Classpath và dependency graph.
- Resource được filter hoặc copy vào output.
- Build profile, feature flag và biến môi trường.

Nếu key chỉ hash file `.java` mà bỏ qua annotation processor version, một thay đổi processor có thể làm output generated code cũ được dùng lại. Nếu không tính resource filtering config, file resource có thể không được tạo lại dù placeholder hoặc encoding đã thay đổi.

Task analysis có thể phụ thuộc source, bytecode, classpath, rule profile, scanner version và exclusion configuration. Task coverage phụ thuộc test execution data và class files đúng build. Hãy xác định các quan hệ này trước khi bật cache.

## Cache invalidation và phiên bản hóa cache

Cache cần có quy tắc hết hiệu lực. Một cache cũ không nhất thiết sai, nhưng cần biết khi nào nó không còn tương thích.

Các lý do phổ biến để invalidation:

- Dependency manifest hoặc lockfile thay đổi.
- JDK, compiler, build tool hoặc plugin được nâng cấp.
- Build flags, profile hoặc generated-code configuration thay đổi.
- OS/architecture hoặc container image thay đổi.
- Scanner, analyzer, Quality Profile hoặc rule set thay đổi.
- Cấu trúc output hoặc định dạng cache thay đổi.
- Phát hiện cache corruption hoặc cache poisoning.

### Dùng namespace/version prefix

Thêm version prefix vào cache key giúp chủ động vô hiệu hóa cache khi schema hoặc chính sách thay đổi:

```text
linux-jdk17-maven-v1-<dependency-hash>
linux-jdk17-maven-v2-<dependency-hash>
```

Khi thay đổi cách tạo hoặc kiểm tra cache, tăng `v1` lên `v2` để không tái sử dụng dữ liệu cũ. Không cần xóa toàn bộ cache nếu chỉ một nhóm key cần được thay thế; namespace mới cho phép cache cũ hết hạn theo retention policy.

### Không invalidation theo cảm tính

Xóa cache toàn bộ khi pipeline lỗi có thể làm mất thời gian và che giấu nguyên nhân thật. Hãy xác định cache nào bị ảnh hưởng, xem key, metadata và log restore/save. Nếu cache miss mà pipeline chạy đúng, đó là hành vi bình thường. Nếu cache hit tạo output sai, cần sửa key hoặc task input, không chỉ xóa cache một lần rồi tiếp tục dùng cấu hình thiếu input.

## Fallback key: dùng đúng nơi

Một số hệ thống cho phép khôi phục cache gần giống khi key chính không tồn tại. Điều này có thể hữu ích cho dữ liệu tải về, nhưng nguy hiểm với output được coi là kết quả kiểm tra.

| Dữ liệu | Fallback key rộng có phù hợp? | Lý do |
|---|---|---|
| Package download cache | Có thể, nếu package manager resolve và xác minh lại theo dependency hiện tại. | Cache chỉ tăng tốc tải; dependency graph vẫn được kiểm tra. |
| Compiler/build output | Thường không, trừ khi build system tự xác minh đầy đủ task inputs. | Output có thể thuộc source hoặc toolchain khác. |
| Test result/report | Không nên dùng fallback tùy tiện. | Có thể bỏ qua test hoặc dùng kết quả của dữ liệu khác. |
| Coverage report | Không. | Coverage phải được tạo từ test và class files của snapshot cần đánh giá. |
| Quality Gate/findings | Không. | Quyết định phải dựa trên phân tích hiện tại, đúng commit và rule/profile. |
| Scanner plugin download cache | Có thể, nếu version và integrity được xác minh. | Có thể tái sử dụng file công cụ bất biến theo version/digest. |

Nếu dùng fallback cho package cache, pipeline vẫn phải resolve dependency như bình thường và fail nếu package không đáp ứng checksum/lockfile. Không được xem “đã khôi phục cache” là “đã xác nhận dependency đúng”.

## Bảo vệ cache khỏi poisoning và rò rỉ dữ liệu

Cache có thể được ghi bởi một workflow và đọc bởi workflow khác. Nếu mức tin cậy không được phân tách, mã PR chưa được review có thể đưa dữ liệu vào cache mà job đặc quyền sau đó sử dụng.

Các rủi ro cần xem xét:

- **Cache poisoning:** dữ liệu bị thay đổi để job sau dùng output hoặc executable không mong muốn.
- **Cross-branch contamination:** cache của nhánh này được dùng cho nhánh khác dù input hoặc trust level khác.
- **Cross-repository access:** cache chứa source, package nội bộ hoặc metadata bị đọc ngoài phạm vi.
- **Secret leakage:** cache vô tình chứa credential, file cấu hình có token hoặc output nhạy cảm.
- **Cache overwrite/race:** nhiều run cùng ghi một key nhưng output không tương đương.
- **Untrusted cache restore:** job release/deploy dùng cache được tạo bởi PR/fork.

### Tách cache theo mức độ tin cậy

Không dùng chung cache ghi được giữa PR từ fork và workflow phát hành có quyền cao. Có thể phân tách theo repository, trust level, branch class hoặc namespace. Cần hiểu chính sách truy cập cache của CI provider: một số nền tảng có quy tắc chia sẻ cache giữa nhánh và PR riêng, không thể suy ra chỉ từ tên key.

Nguyên tắc an toàn:

- PR không tin cậy không được ghi vào cache mà job đặc quyền sẽ thực thi hoặc tin cậy.
- Job publish/deploy không nên restore cache từ nguồn không được phép.
- Không lưu secret, signing key hoặc credential trong cache.
- Hạn chế quyền ghi cache và dùng runner cô lập cho mã PR.
- Kiểm tra digest hoặc metadata của dữ liệu quan trọng trước khi dùng.
- Xem cache là dữ liệu có thể bị đầu độc nếu nguồn tạo không đáng tin.

Prefix trong key giúp phân loại nhưng không tự tạo ranh giới quyền. Cần kết hợp quyền truy cập cache, phạm vi runner và chính sách của nền tảng.

### Không cache dữ liệu nhạy cảm

Tránh cache các file như `.env`, credential, token, private key, file cấu hình chứa mật khẩu, dữ liệu khách hàng hoặc database dump. Nếu cache chứa package nội bộ hoặc source cần bảo vệ, giới hạn quyền đọc và thời hạn lưu. Dọn cache khi phát hiện secret bị ghi nhầm và xử lý credential như một sự cố có thể đã bị lộ.

## Đảm bảo kết quả cache thuộc đúng commit

Mọi kết quả kiểm tra có ảnh hưởng tới PR phải gắn với đúng source SHA và base SHA. Tên nhánh không đủ vì nhánh có thể được force push hoặc cập nhật trong lúc CI chạy.

Một lần chạy nên lưu:

- Repository/project và PR ID.
- Source/head SHA và target/base SHA.
- Run ID/job ID và trigger.
- Cache key, cache hit/miss và nguồn cache nếu nền tảng cung cấp.
- Toolchain, scanner, rule/profile và cấu hình.
- Artifact/report name và digest.
- Trạng thái task: executed, restored-from-cache, skipped, failed hoặc cancelled.

Trước khi tổng hợp Quality Gate, kiểm tra các kết quả đến từ cùng snapshot. Nếu head SHA đã thay đổi, run cũ phải được đánh dấu stale/superseded và không được dùng làm trạng thái hiện tại.

### Coverage và test report phải là kết quả của snapshot hiện tại

Không khôi phục `coverage.xml`, JaCoCo execution data hoặc test report từ một key rộng rồi gắn vào commit mới. Nếu test result caching được bật, build system phải chứng minh toàn bộ input của test không thay đổi và policy cho phép dùng lại kết quả. Nếu không, chạy test và tạo report mới.

Coverage phải dùng class files và source mapping tương ứng với cùng build. Nếu class files được lấy từ cache, cần bảo đảm cache key bao gồm đầy đủ source, compiler, flags và dependency. Nếu không thể xác minh, compile lại và tạo report mới.

### Findings và Quality Gate không phải cache dùng chung

Có thể cache dữ liệu tải scanner hoặc trạng thái incremental theo cơ chế chính thức. Nhưng findings và gate cần được tính hoặc xác nhận cho commit hiện tại, với rule/profile và new-code reference hiện hành. Không dùng file `quality-gate.json` của run cũ để báo pass cho PR mới.

Nếu scanner server quản lý snapshot theo project/branch, hãy dùng API và cơ chế tích hợp của scanner để lấy kết quả đúng task/analysis ID. Không dựa vào dashboard đang hiển thị trạng thái mới nhất nếu nó chưa xác nhận đúng commit của PR.

## Kiểm soát cache trong từng hệ sinh thái

### Maven

Maven local repository thường chứa dependency đã tải. Có thể cache thư mục repository giữa các run để giảm tải network, nhưng cần kiểm soát:

- POM, parent POM, BOM, settings và profile ảnh hưởng dependency resolution.
- Snapshot và dependency có thể thay đổi theo thời gian.
- Repository mirror và nguồn package.
- Checksum/verification và chính sách artifact bất biến.
- Không dùng `target` như cache output tổng quát nếu không có cơ chế đảm bảo input/output.

Với dependency snapshot hoặc package được phép ghi đè, cần chính sách cập nhật rõ. Cache không thay thế việc resolve và xác minh dependency theo cấu hình hiện tại.

### Gradle

Gradle có dependency cache và build cache. Dependency cache giúp tái sử dụng module đã tải; build cache tái sử dụng output của task cacheable dựa trên input/output được khai báo.

Để build cache đáng tin:

- Khai báo input/output chính xác cho custom task.
- Không đánh dấu cacheable task có tác dụng phụ không được mô hình hóa.
- Kiểm tra toolchain, compiler flags, classpath và generated input.
- Dùng remote cache có quyền đọc/ghi tách biệt theo trust level.
- Chỉ cho workflow tin cậy ghi cache dùng chung nếu PR không tin cậy có thể tác động đến nội dung cache.

Nếu task đọc biến môi trường hoặc file ngoài project, phải khai báo chúng như input hoặc không cache task đó. Một task phụ thuộc thời gian hiện tại, network response không cố định hoặc trạng thái dịch vụ ngoài thường không thể cache an toàn nếu không mô hình hóa các yếu tố này.

### Node và package manager

Với npm, pnpm hoặc Yarn, ưu tiên cache package store/cache do package manager quản lý thay vì mặc định cache toàn bộ `node_modules`. Lockfile và phiên bản package manager cần tham gia vào cache key. Native module có thể phụ thuộc OS, architecture và Node ABI, vì vậy cần phân vùng cache phù hợp.

Không bỏ qua package lifecycle script hoặc cơ chế integrity của package manager. Cache package không làm dependency trở nên đáng tin nếu nguồn tải hoặc lockfile không được kiểm soát.

### Container build

Docker/BuildKit có thể tái sử dụng layer khi instruction và các input liên quan không đổi. Để tránh layer cũ:

- Đặt các bước ít thay đổi như cài dependency trước các bước copy source khi phù hợp.
- Khai báo đúng file đầu vào cho `COPY` và build arguments.
- Pin base image theo version/digest trong luồng cần tái lập.
- Không để script tải nội dung thay đổi nhưng không tạo invalidation cho layer.
- Phân tách cache ghi được giữa PR không tin cậy và workflow phát hành.
- Dùng secret mount phù hợp, tránh ghi secret vào layer.

Cache layer không thay thế việc xác minh image cuối cùng. Image được publish cần digest, nguồn tạo và quy trình promotion riêng.

## Cache cho scanner và phân tích tăng dần

Phân tích tăng dần có thể giảm thời gian bằng cách chỉ xử lý phần thay đổi hoặc tái sử dụng dữ liệu trung gian. Nhưng cần bảo đảm scanner biết baseline và trạng thái trước đó tương ứng với đúng project/branch.

Khi dùng incremental analysis:

1. Ghi nhận source SHA, base SHA và branch.
2. Xác minh scanner có dữ liệu nền cần thiết và không bị thiếu snapshot.
3. Giữ nguyên Quality Profile/rule version hoặc ghi nhận thay đổi.
4. Khi thay đổi rule, analyzer hoặc source scope, chạy full analysis nếu hướng dẫn công cụ yêu cầu.
5. Không so sánh kết quả incremental với full analysis nếu hai phạm vi không tương đương mà không giải thích.
6. Khi cache hỏng hoặc không tương thích, fallback sang phân tích đầy đủ.

Một cache miss có thể làm phân tích lâu hơn nhưng không nên làm giảm chất lượng kết quả. Nếu scanner không thể tạo kết quả đáng tin vì cache/state bị lỗi, pipeline cần báo analysis error thay vì dùng kết quả cũ.

## Xử lý cache miss, lỗi cache và cache corruption

Cache miss là bình thường: dữ liệu chưa từng được lưu, đã hết hạn hoặc key thay đổi. Pipeline nên tiếp tục bằng cách tải/build/phân tích lại từ nguồn chính thức.

Cache corruption khác với cache miss. Nếu file tải về sai checksum, archive không giải nén được hoặc output không tương thích, hãy bỏ cache đó và tái tạo. Không cố tiếp tục bằng file hỏng.

Một chiến lược xử lý:

1. Xác định cache key và loại dữ liệu.
2. Kiểm tra log restore, save, nguồn cache và metadata.
3. Nếu miss, chạy tác vụ bình thường và ghi cache mới nếu phù hợp.
4. Nếu integrity check thất bại, loại bỏ entry và tải/build lại.
5. Nếu cache hit nhưng output sai, tìm input bị thiếu trong key hoặc task metadata.
6. Tăng cache schema version khi thay đổi cấu trúc hoặc chính sách.
7. Chạy lại kiểm tra trên cùng commit và so sánh kết quả với cache tắt.

Không nên cho phép cache failure làm pipeline pass nếu cache chứa output bắt buộc và không có đường fallback. Ngược lại, một lỗi cache không ảnh hưởng correctness có thể được ghi nhận như warning trong khi tác vụ được thực hiện lại từ đầu.

## Đo hiệu quả cache

Cache tốt cần giảm thời gian mà không làm giảm độ tin cậy. Theo dõi:

- Cache hit rate theo loại cache.
- Thời gian tiết kiệm được so với cache miss.
- Thời gian restore/save và kích thước dữ liệu.
- Tỷ lệ cache entry bị invalidation hoặc hết hạn.
- Số lần checksum/integrity validation thất bại.
- Số lần build/test phải chạy lại do cache không hợp lệ.
- Tỷ lệ flaky test và regression sau khi bật caching.
- Thời gian pipeline tổng thể và critical path.
- Tỷ lệ coverage/report/scanner result gắn đúng SHA.

Hit rate cao không đồng nghĩa cache tốt. Nếu cache key quá rộng, hit rate có thể cao nhưng output sai. Nếu key quá hẹp, hit rate thấp nhưng correctness vẫn đúng. Cần đánh giá cùng thời gian tiết kiệm, độ ổn định và độ chính xác của kết quả.

### So sánh cache bật và tắt

Khi triển khai cache mới, chạy một số lần trên cùng commit và môi trường:

- Lần đầu không có cache để đo cold run.
- Lần sau với cache để đo warm run.
- Một lần sau khi thay đổi dependency/toolchain để xác nhận invalidation.
- Một lần chạy không có quyền đọc cache hoặc cache bị xóa để kiểm tra fallback.
- So sánh test result, coverage, findings và Quality Gate giữa các lần.

Nếu output khác nhau khi đầu vào không đổi, cần điều tra tính không deterministic hoặc cache correctness trước khi mở rộng. Nếu output giống nhau nhưng thời gian không giảm đáng kể, chi phí restore/save có thể lớn hơn lợi ích.

## Quy trình triển khai cache an toàn

1. **Lập danh sách cache:** ghi loại dữ liệu, producer, consumer, mức tin cậy và thời hạn.
2. **Xác định input/output:** tìm mọi file, tool, version, biến môi trường và service có thể ảnh hưởng kết quả.
3. **Thiết kế key:** đưa đủ input vào key; thêm OS/toolchain/lockfile và schema prefix theo loại cache.
4. **Chọn phạm vi chia sẻ:** quyết định cache nào dùng chung giữa nhánh, repository hoặc trust level; giới hạn quyền ghi/đọc.
5. **Đặt fallback:** chỉ dùng fallback rộng cho dữ liệu có thể resolve/verify lại; không fallback mù cho build/test/coverage/gate.
6. **Thiết lập invalidation:** xác định điều kiện đổi key, tăng namespace và xử lý cache corruption.
7. **Gắn metadata:** lưu run ID, commit SHA, tool versions, cache key và trạng thái hit/miss.
8. **Kiểm thử correctness:** so sánh kết quả cache bật/tắt trên cùng snapshot và sau khi thay đổi input.
9. **Đo hiệu năng:** so sánh cold/warm run, restore/save overhead và critical path.
10. **Mở rộng có kiểm soát:** áp dụng theo repository hoặc loại job, theo dõi sai lệch và có phương án tắt cache nhanh.

## Ví dụ tổng hợp: cache trong pipeline Java

Một repository Java dùng Maven, JaCoCo và scanner trong CI. Pipeline cần giảm thời gian tải dependency và giữ coverage/analysis đúng với commit PR.

Nhóm triển khai:

1. Cache `~/.m2/repository` theo OS, JDK, cache schema version và hash của các POM/lock metadata liên quan.
2. Không dùng cache fallback cho `target/classes`, test report hoặc `jacoco.exec`.
3. Chạy Maven build và test trên source SHA hiện tại; tạo class files và coverage execution data mới.
4. Chạy analyzer cần bytecode sau compile, với scanner/rule profile đã ghi version.
5. Gắn test report, coverage report và analysis task với cùng source SHA, base SHA và run ID.
6. Nếu PR có commit mới trong lúc pipeline chạy, đánh dấu run cũ stale; không dùng report cũ cho head mới.
7. Nếu cache dependency miss hoặc lỗi integrity, Maven resolve lại từ repository đã cấu hình và tiếp tục theo quy trình.
8. Nếu cache build output được bật qua cơ chế task cache, chỉ cho phép task có input/output đầy đủ và kiểm tra output tương đương khi cache bật/tắt.

Trong trường hợp lockfile/POM hoặc JDK thay đổi, key dependency cache thay đổi hoặc resolver kiểm tra lại dependency. Khi scanner hoặc Quality Profile thay đổi, nhóm invalidates cache phân tích theo hướng dẫn công cụ và chạy lại analysis. Coverage vẫn được tạo từ test thực thi trên snapshot hiện tại.

Như vậy, pipeline tận dụng cache ở nơi có thể tái sử dụng an toàn, nhưng vẫn tạo bằng chứng mới cho những điều kiện quyết định chất lượng của PR.

## Checklist tái sử dụng cache mà không làm sai kết quả

- [ ] Đã phân biệt dependency cache, build cache, test cache, scanner cache và artifact.
- [ ] Mỗi cache có owner, producer, consumer và mục đích rõ.
- [ ] Cache key phản ánh đầy đủ input có thể ảnh hưởng output.
- [ ] Key có OS/architecture/toolchain khi output phụ thuộc môi trường.
- [ ] Manifest/lockfile, plugin và cấu hình liên quan được tính vào key.
- [ ] Có schema/version prefix để invalidation khi cấu trúc cache thay đổi.
- [ ] Fallback key rộng chỉ dùng cho dữ liệu có thể resolve/verify lại.
- [ ] Không khôi phục coverage report, test result hoặc Quality Gate từ key không tương đương.
- [ ] Test cache chỉ bật cho task deterministic, có input/output đầy đủ và được policy cho phép.
- [ ] Cache không chứa secret, credential, private key hoặc dữ liệu nhạy cảm.
- [ ] Cache PR không tin cậy không được dùng làm nguồn cho job publish/deploy đặc quyền.
- [ ] Cache integrity được kiểm tra và cache corruption dẫn tới rebuild/tải lại.
- [ ] Artifact và report gắn với đúng commit SHA, base SHA và run ID.
- [ ] Scanner/rule/profile version được ghi nhận khi dùng incremental analysis.
- [ ] Cache miss luôn có đường fallback đúng; cache không phải nguồn sự thật.
- [ ] Đã so sánh kết quả cache bật/tắt trên cùng snapshot.
- [ ] Theo dõi hit rate cùng thời gian tiết kiệm, lỗi và độ chính xác.

Tái sử dụng cache hiệu quả đòi hỏi cân bằng giữa tốc độ và tính đúng đắn. Hãy chọn cache theo loại dữ liệu, xây key từ toàn bộ input có ảnh hưởng, tách cache theo mức độ tin cậy và đặt quy tắc invalidation rõ ràng. Dependency cache có thể dùng fallback nếu package manager resolve và xác minh lại; build/test/coverage/findings cần gắn với đúng snapshot và không được lấy từ cache rộng thiếu căn cứ. Khi cache miss có thể chạy lại bình thường, cache corruption được loại bỏ và mọi kết quả Quality Gate đều truy vết được tới commit cùng cấu hình, pipeline sẽ nhanh hơn mà vẫn giữ được độ tin cậy.
