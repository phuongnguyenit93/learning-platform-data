# Tái sử dụng cấu hình bằng YAML anchors, definitions và pipes

## 1. Mục tiêu bài học

Trong Bitbucket Cloud, file `bitbucket-pipelines.yml` tại gốc repository xác định cách chạy build, kiểm thử, đóng gói và các bước tích hợp trong quá trình phát triển Git, pull request (PR) và phát hành. Khi dự án có nhiều branch, nhiều kiểu pipeline hoặc nhiều môi trường, việc sao chép nguyên một step cho từng nơi dễ tạo ra cấu hình **dài, lệch phiên bản, khó review và dễ mắc lỗi bảo mật**.

Bài học thuộc chương **Pipeline nâng cao** của module cộng tác Bitbucket Cloud. Sau bài, người học có thể:

- Giải thích **YAML anchor (`&`)**, **alias (`*`)** và **merge key (`<<:`)** trong cấu hình pipeline.
- Tạo các step có thể tái sử dụng bằng `definitions.steps` và thay đổi đúng một số thuộc tính của step khi gọi lại.
- Khai báo `definitions.caches` và `definitions.services` để dùng nhất quán trên nhiều step.
- Phân biệt **anchor/alias**, **definitions** và **pipe**; biết phạm vi tái sử dụng của từng cơ chế.
- Dùng **Bitbucket Pipe** trong `script` để gọi một tích hợp có sẵn với các biến đầu vào an toàn.
- Tách build/test khỏi thông báo hoặc triển khai; hiểu vì sao các step có môi trường chạy tách biệt và artifact phải được truyền rõ ràng.
- Nhận diện lỗi YAML, ghi đè `script` ngoài ý muốn, thiếu biến pipe, cache sai đường dẫn và pipe version không ổn định.
- Thiết kế PR review, merge checks và secret management phù hợp khi tái sử dụng pipeline cho nhiều nhánh.
- Biết khi nào cân nhắc **Step config** hoặc **shared Pipelines configurations** thay cho việc sao chép cấu hình sang nhiều repository.

> **Phạm vi:** Bitbucket **Cloud Pipelines**. Ví dụ dùng dự án Java/Maven minh họa; có thể thay bằng Gradle, Node.js hoặc công cụ khác nếu sửa image, commands và caches. Những giá trị workspace/repository, endpoint và bí mật đều là giả định. Không đưa pipe triển khai thật hoặc credential production vào bài thực hành khi chưa được phê duyệt.

## 2. Vì sao cần tái sử dụng cấu hình?

Giả sử repository `api-service` có ba luồng CI:

1. **Pull request**: kiểm tra compile, unit test và package trước khi review.
2. **develop**: chạy cùng bộ kiểm tra trên nhánh tích hợp.
3. **main**: kiểm tra tương tự, sau đó thông báo đội vận hành hoặc kích hoạt một bước phát hành được phê duyệt.

Nếu sao chép khối `image`, `caches`, `script` và `artifacts` ở cả ba vị trí, chỉ cần một thay đổi Maven/JDK hoặc lệnh test bị quên ở một nhánh là kết quả CI không còn nhất quán.

```text
                        bitbucket-pipelines.yml
                                  |
                    +-------------+-------------+
                    |                           |
              definitions                   pipelines
                    |                           |
             +------+------+         +----------+----------+
             |             |         |          |          |
          caches         steps      PR       develop      main
             |             |         |          |          |
         maven-deps    &verify ---- *verify --- *verify --- *verify
                           |
                       Image / script
                       Cache / artifacts

           Pipes (trong script của một step)
                    |
       Hoạt động đóng gói: thông báo, upload,
       triển khai, tích hợp với dịch vụ bên ngoài
```

Tái sử dụng tốt cần **một nguồn chuẩn cho logic giống nhau** và vẫn thể hiện rõ những điểm khác nhau giữa các luồng. Không nên dùng abstraction quá mức khiến reviewer không biết pipeline thực sự sẽ chạy lệnh nào.

## 3. So sánh ba cơ chế chính

| Cơ chế | Bản chất | Phạm vi điển hình | Ví dụ |
| --- | --- | --- | --- |
| **YAML anchor và alias** | Tính năng cú pháp YAML dùng để đặt tên rồi tham chiếu **một đoạn dữ liệu YAML** | Trong cùng tài liệu `bitbucket-pipelines.yml` | `&verify`, `*verify` |
| **`definitions`** | Khối cấu hình chính thức của Bitbucket chứa khai báo có thể dùng chung | Trong pipeline config, ở top level | `definitions.steps`, `definitions.caches`, `definitions.services` |
| **Pipe** | Thành phần tích hợp đóng gói logic trong container, được gọi từ `script` | Trong một step chạy pipeline | `pipe: atlassian/slack-notify:2.0.0` |

**Chúng bổ sung nhau, không thay thế nhau:** Có thể đặt một step đã được định nghĩa sẵn trong `definitions.steps`, gắn anchor để dùng lại ở nhiều pipeline và gọi pipe bên trong `script` của step đó.

Những việc **không tự xảy ra**:

- Anchor không tạo biến môi trường hay đảm bảo secret được bảo vệ.
- `definitions.steps` không tự chạy step; phải tham chiếu trong `pipelines`.
- `definitions.caches` không tự bật cache; step phải khai báo `caches`.
- `definitions.services` không tự khởi chạy database; step phải liệt kê `services`.
- Pipe không phải một pipeline đầy đủ, không thay thế PR approval/merge checks và không tự có quyền gọi tài nguyên production.

## 4. YAML anchors, aliases và merge key

### 4.1. Anchor `&name` và alias `*name`

Trong YAML, ký tự `&` đặt một tên cho phần dữ liệu được khai báo, còn `*` dùng lại phần đó. Bitbucket cho phép đặt anchor ở phần step để nhiều nhánh dùng cùng cấu hình.

Ví dụ hoàn chỉnh, giả sử repository đã có `pom.xml`:

```yaml
image: maven:3.9-eclipse-temurin-21

definitions:
  steps:
    - step: &build-test
        name: Build and test
        caches:
          - maven
        script:
          - java -version
          - mvn -B -ntp clean verify

pipelines:
  branches:
    develop:
      - step: *build-test
    main:
      - step: *build-test
```

Khi branch `develop` hoặc `main` được push, hai luồng sử dụng cùng bộ lệnh và cache, thay vì hai bản sao dễ lệch nhau. Step được đặt tên trong `definitions.steps` chỉ là **khai báo**, chưa thực thi cho đến khi được tham chiếu.

Theo hướng dẫn Atlassian, tên anchor/alias **không dùng** các ký tự `[`, `]`, `{`, `}` hoặc dấu phẩy `,`. Nên dùng tên ngắn, rõ nghĩa như `&build-test`, `&security-scan`, `&publish-report`; tránh tên mơ hồ như `&step1`.

### 4.2. Ghi đè một số thuộc tính với `<<:`

Nếu muốn pipeline trên `main` có tên hiển thị riêng mà vẫn chạy y nguyên script:

```yaml
image: maven:3.9-eclipse-temurin-21

definitions:
  steps:
    - step: &build-test
        name: Build and test
        caches:
          - maven
        script:
          - mvn -B -ntp clean verify

pipelines:
  branches:
    develop:
      - step: *build-test
    main:
      - step:
          <<: *build-test
          name: Verify main before release
```

Ở nhánh `main`, `<<: *build-test` đưa các trường từ step gốc vào mapping mới, sau đó `name` ở nơi gọi ghi đè tên. `script` và `caches` vẫn được kế thừa.

**Điểm hay nhầm:** `<<:` làm việc trên **mapping**, không phải một phép “nối thêm các lệnh” vào danh sách. Nếu gọi lại với một `script` mới, **danh sách `script` của step gốc bị thay thế**.

### 4.3. Ghi đè `script` là thay cả danh sách

Ví dụ:

```yaml
definitions:
  steps:
    - step: &verify
        name: Verify
        script:
          - mvn -B test
          - mvn -B verify

pipelines:
  branches:
    main:
      - step:
          <<: *verify
          script:
            - echo "Chỉ chạy câu lệnh này"
```

Kết quả trên `main` **không chạy** `mvn test` hoặc `mvn verify` nữa: danh sách mới thay thế danh sách gốc. Đây là lỗi nguy hiểm nếu tác giả nghĩ rằng `echo` được “thêm” vào phía cuối.

Cách an toàn hơn:

- Muốn thay **tên step** hoặc `deployment`, dùng `<<:` nhưng không chạm `script`.
- Muốn thêm một hành động sau test, tạo **step tiếp theo** hoặc khai báo một step khác với script đầy đủ.
- Muốn chia sẻ nhiều dòng lệnh khó chỉnh, đưa phần chung vào **script đã kiểm tra và version-control** trong repository rồi gọi nó từ các step; không lạm dụng YAML merge cho danh sách.
- Khi có override, reviewer phải đối chiếu **cấu hình sau khi kế thừa** để xác nhận test/scan không bị vô hiệu hóa.

### 4.4. Những quy tắc YAML cần giữ

- Thụt dòng bằng khoảng trắng, **không dùng tab**.
- Anchor phải được khai báo trước khi alias dùng nó trong cùng tài liệu.
- `- step: *verify` dùng lại nguyên mapping step; `- step: <<: *verify` mở rộng mapping để có thể ghi đè.
- Một anchor của YAML **không** là môi trường shell variable; `&verify` không liên quan `$VERIFY`.
- Không tạo hai key cùng tên trong một mapping với kỳ vọng YAML sẽ gộp cả hai.
- Dùng Bitbucket Pipelines YAML validator để kiểm tra; YAML parse đúng chưa chắc đã đúng schema hoặc đúng hành vi khi chạy.

## 5. `definitions.steps`: thư viện step trong một file

### 5.1. Khai báo step một lần

`definitions.steps` chứa danh sách step có thể tái sử dụng. Mỗi mục thường có `step: &anchor` và những trường của step như `name`, `image`, `caches`, `services`, `script`, `artifacts`.

```yaml
definitions:
  steps:
    - step: &unit-tests
        name: Unit tests
        image: maven:3.9-eclipse-temurin-21
        caches:
          - maven
        script:
          - mvn -B -ntp test

    - step: &package
        name: Package
        image: maven:3.9-eclipse-temurin-21
        caches:
          - maven
        script:
          - mvn -B -ntp package
        artifacts:
          - "target/*.jar"

pipelines:
  branches:
    develop:
      - step: *unit-tests
      - step: *package
    main:
      - step: *unit-tests
      - step: *package
```

Ở ví dụ này `package` có thể chạy test lại theo Maven lifecycle, vì Maven `package` bao gồm giai đoạn test khi không bỏ qua. Nếu mục tiêu chỉ chạy test một lần, thiết kế một step `clean verify` tạo JAR và chuyển **artifact** cho step kế tiếp thay vì build lại từ đầu.

### 5.2. Tái sử dụng không đồng nghĩa chia sẻ filesystem

Hai step liên tiếp có **môi trường container riêng**. File vừa build trong step đầu **không tự hiện trong step sau** trừ khi được chuyển qua `artifacts` theo quy tắc Bitbucket.

```yaml
image: maven:3.9-eclipse-temurin-21

definitions:
  steps:
    - step: &build
        name: Build once
        caches:
          - maven
        script:
          - mvn -B -ntp clean verify
        artifacts:
          - "target/*.jar"
    - step: &inspect
        name: Inspect JAR artifact
        script:
          - ls -la target
          - test -n "$(find target -maxdepth 1 -name '*.jar' -print -quit)"

pipelines:
  branches:
    main:
      - step: *build
      - step: *inspect
```

Bài minh họa giả định Maven project thực sự tạo JAR trong `target/`. Với multi-module hoặc Gradle, phải thay artifact paths. Cache có mục đích tăng tốc tải dependency, **không phải** thay `artifacts` khi chuyển build output qua step.

### 5.3. Tên có ý nghĩa hơn số thứ tự

Thay vì `&step-1`, `&step-2`, nên dùng `&compile-test`, `&scan-dependencies`, `&notify-success`. Khi một logic thay đổi, có thể tìm mọi nơi sử dụng anchor trong file và xác định phạm vi tác động trước khi merge.

Không tái sử dụng step deployment có secret production ở mọi nhánh chỉ để tránh viết lại YAML. **Ranh giới quyền môi trường** quan trọng hơn việc rút ngắn cấu hình.

## 6. `definitions.caches`: tái sử dụng dependency cache

### 6.1. Cache được định nghĩa sẵn

Bitbucket cung cấp cache tên `maven`, `gradle`, `node` và các lựa chọn khác. Ví dụ trong step:

```yaml
caches:
  - maven
```

Cache `maven` lưu phụ thuộc theo đường dẫn thông thường `~/.m2/repository`. Cache `gradle` tương ứng với `~/.gradle/caches`. Những cache này có thể bị xóa, chưa được tạo ở lần chạy đầu hoặc hết hạn. **Build phải đúng kể cả khi cache rỗng.**

### 6.2. Custom cache trong `definitions.caches`

Khi muốn cache riêng với khóa phụ thuộc một số file của project:

```yaml
definitions:
  caches:
    maven-deps:
      key:
        files:
          - pom.xml
      path: ~/.m2/repository

  steps:
    - step: &verify
        name: Verify Maven
        image: maven:3.9-eclipse-temurin-21
        caches:
          - maven-deps
        script:
          - mvn -B -ntp clean verify

pipelines:
  default:
    - step: *verify
```

Trong đó:

- `maven-deps` là tên cache do nhóm đặt.
- `path` xác định thư mục lưu phụ thuộc.
- `key.files` làm khóa cache phụ thuộc vào nội dung file được chỉ định; sửa `pom.xml` có thể tạo cache khác.
- Step **phải** dùng `caches: - maven-deps`; chỉ định nghĩa tên ở `definitions` thì không tự bật cache.

**Multi-module:** nếu thay đổi dependency còn ở các `pom.xml` con, nên điều chỉnh danh sách file key hoặc dùng mẫu phù hợp theo tài liệu cache. Việc chỉ có `pom.xml` root có thể chưa phản ánh mọi thay đổi dependency ở module khác.

Không đưa token registry/private Maven settings có password vào cache/artifact. Cache mang tính tối ưu hiệu năng, không phải vùng lưu secret.

## 7. `definitions.services`: dịch vụ dùng chung cho integration test

Khi các step cần PostgreSQL, Redis hoặc một database test, có thể khai báo container dịch vụ một lần rồi tham chiếu từ step.

Ví dụ dưới sử dụng dữ liệu **kiểm thử không nhạy cảm** và mật khẩu lấy từ secured variable `CI_DB_PASSWORD`:

```yaml
image: maven:3.9-eclipse-temurin-21

definitions:
  services:
    postgres-test:
      image: postgres:16
      variables:
        POSTGRES_DB: app_test
        POSTGRES_USER: test_user
        POSTGRES_PASSWORD: $CI_DB_PASSWORD

  steps:
    - step: &integration-tests
        name: Integration tests
        services:
          - postgres-test
        caches:
          - maven
        script:
          - mvn -B -ntp verify

pipelines:
  branches:
    develop:
      - step: *integration-tests
```

Cách hiểu:

1. `definitions.services.postgres-test` mô tả cách tạo service container.
2. `services: - postgres-test` trong step **thực sự yêu cầu** chạy service.
3. Step build kết nối database test qua host/port theo cơ chế service container của Pipelines và cấu hình ứng dụng.
4. Service tồn tại trong phạm vi **step**, không trở thành database production hay môi trường lưu dữ liệu lâu dài.
5. Integration tests chỉ chạy nếu Maven project khai báo plugin/profile và kết nối database phù hợp; tên `Integration tests` không tự bảo đảm điều đó.

**Vận hành:** Kiểm tra tương thích PostgreSQL image, mức memory của step/service và thời điểm database sẵn sàng trước khi chạy test. Với các bước nâng cao, cần health check/wait strategy, nhưng không cho pipeline truy cập production DB để “tận dụng” sẵn dữ liệu thật.

## 8. Ví dụ tích hợp: anchors, definitions và branch/PR

Đây là một cấu hình **hoàn chỉnh** dùng Maven project `pom.xml` tại root. Mục tiêu là tái sử dụng cùng bước kiểm thử cho PR, `develop` và `main`, có cache tùy chỉnh, nhưng chỉ `main` đi tiếp đến một bước thông báo có cấu hình riêng.

```yaml
image: maven:3.9-eclipse-temurin-21

definitions:
  caches:
    maven-deps:
      key:
        files:
          - pom.xml
      path: ~/.m2/repository

  steps:
    - step: &verify-java
        name: Verify Java
        caches:
          - maven-deps
        script:
          - java -version
          - mvn -version
          - mvn -B -ntp clean verify
        artifacts:
          - "target/*.jar"
          - "target/surefire-reports/**"

    - step: &summarize
        name: Summarize successful build
        script:
          - echo "Java verification completed"
          - echo "Commit $BITBUCKET_COMMIT"

pipelines:
  pull-requests:
    "**":
      - step: *verify-java

  branches:
    develop:
      - step: *verify-java

    main:
      - step:
          <<: *verify-java
          name: Verify main
      - step: *summarize
```

### 8.1. Điều gì được tái sử dụng?

| Thành phần | Được định nghĩa ở đâu? | Dùng lại ở đâu? |
| --- | --- | --- |
| `maven-deps` | `definitions.caches` | Step `&verify-java` |
| `&verify-java` | `definitions.steps` | PR, develop, main |
| `<<: *verify-java` | Mục `branches.main` | Đổi `name`, giữ script/cache/artifacts |
| `&summarize` | `definitions.steps` | Sau build trên main |
| `BITBUCKET_COMMIT` | Biến chuẩn của Pipelines | In commit trong log |

Những luồng này **không tự tạo deployment** và không gửi dữ liệu ra dịch vụ ngoài. Khi thay `&summarize` bằng pipe hoặc lệnh triển khai, cần review quyền và biến môi trường.

### 8.2. Cảnh báo trùng pipeline

Một commit ở source branch có PR mở có thể kích hoạt **PR pipeline** và pipeline theo `branches`/`default` nếu các điều kiện cùng khớp. Vì vậy, khi thiết kế CI:

- Đọc sơ đồ trigger trước khi thêm `pull-requests`.
- Tránh chạy test giống hệt nhiều lần nếu không cần bằng chứng tách biệt.
- Không xóa job bắt buộc cho merge checks chỉ để tiết kiệm build minutes.
- Phân biệt pipeline chạy trên source commit với công việc chỉ thực hiện sau khi merge vào main.
- Bảo đảm PR từ fork và những workflow đặc biệt được xử lý đúng theo hạn chế Bitbucket Cloud.

## 9. Pipes: đóng gói thao tác tích hợp thay vì viết script dài

### 9.1. Pipe là gì?

**Pipe** là một cách đóng gói công việc thường gặp thành script chạy trong một **Docker container**, chẳng hạn gửi thông báo, đăng artifact, deploy lên dịch vụ đích hoặc chạy công cụ chất lượng mã. Thay vì viết nhiều lệnh cài CLI và gửi HTTP request, người dùng chọn pipe đã được xuất bản và cung cấp các `variables` nó yêu cầu.

Ví dụ:

```yaml
pipelines:
  custom:
    notify-demo:
      - step:
          name: Send approved Slack notification
          script:
            - pipe: atlassian/slack-notify:2.0.0
              variables:
                WEBHOOK_URL: $SLACK_WEBHOOK_URL
                MESSAGE: "Bitbucket Pipelines demonstration completed"
```

Đây là **ví dụ tham khảo về cú pháp** từ phiên bản pipe được Atlassian dùng trong tài liệu hỗ trợ, **không khẳng định đó là bản mới nhất** ở thời điểm triển khai. Trước khi dùng thật, mở README/repository pipe, chọn **phiên bản cụ thể còn được hỗ trợ** và kiểm tra yêu cầu `variables` của phiên bản đó.

Để thử cấu hình này, phải có Slack Incoming Webhook được tổ chức phê duyệt và `SLACK_WEBHOOK_URL` được lưu làm **secured repository/deployment variable**. Nếu chưa có kết nối, **không cần chạy pipe** trong bài thực hành; có thể kiểm tra cấu trúc YAML qua validator mà không gửi request ra ngoài.

### 9.2. Phân biệt pipe với lệnh shell trong `script`

```yaml
script:
  - echo "Checking build output"
  - pipe: atlassian/slack-notify:2.0.0
    variables:
      WEBHOOK_URL: $SLACK_WEBHOOK_URL
      MESSAGE: "Build completed"
```

- `echo` là **lệnh shell** của container build step.
- `pipe` là **object cấu hình** mà Bitbucket Pipelines thực thi bằng cơ chế Pipe.
- `variables` là đầu vào gửi đến pipe, không phải nơi định nghĩa global variables.
- Pipe cũng chạy trong ngữ cảnh hệ thống được cấp quyền, cần xét image, network, Docker service và chính sách secrets.
- Một step có thể chạy lệnh shell và nhiều pipes theo thứ tự trong `script`.

**Đừng viết** `pipe: ...` như một command string trong shell, và đừng đặt pipe tại `pipelines.branches.main` ngang hàng với `step`: pipe phải xuất hiện trong `script` hoặc vị trí được schema chính thức cho phép như `after-script`.

### 9.3. Chọn Pipe từ nguồn đáng tin

Trước khi thêm pipe:

1. Mở [danh mục Pipes của Bitbucket](https://bitbucket.org/product/features/pipelines/integrations) hoặc tài liệu Integrations tương ứng.
2. Kiểm tra **nhà phát hành** và repository nguồn pipe.
3. Đọc README để xác định phiên bản, biến bắt buộc và tùy chọn.
4. Xem pipe thực hiện gì: gửi dữ liệu gì, gọi API nào, dùng quyền nào.
5. Đánh giá độ tin cậy, lịch sử cập nhật và phụ thuộc bên thứ ba.
6. **Pin phiên bản rõ ràng** đã được đánh giá; tránh `:latest` trong luồng sản xuất có yêu cầu tái lập.
7. Dùng secured variables hoặc secret provider thay vì điền credential vào YAML.
8. Thử trên repo/môi trường lab trước khi cho chạy với quyền production.

Không coi pipe “do Atlassian hoặc bên thứ ba xuất bản” là thay thế cho bảo mật. Pipe có thể thực thi mã trong container và truy cập thông tin mà step được cấp; cần review kỹ như bất cứ dependency CI nào khác.

## 10. Kết hợp pipe với step tái sử dụng

Một step **có pipe trong script** cũng có thể được lưu dưới dạng anchor:

```yaml
definitions:
  steps:
    - step: &notify-success
        name: Notify after successful verification
        script:
          - pipe: atlassian/slack-notify:2.0.0
            variables:
              WEBHOOK_URL: $SLACK_WEBHOOK_URL
              MESSAGE: "Main branch verification succeeded"

pipelines:
  branches:
    main:
      - step:
          name: Verify
          image: maven:3.9-eclipse-temurin-21
          caches:
            - maven
          script:
            - mvn -B -ntp clean verify
      - step: *notify-success
```

**Hành vi quan trọng:** Với luồng tuần tự mặc định, khi step `Verify` thất bại, bước `notify-success` phía sau **không chạy** như một thông báo thất bại. Vì vậy:

- Dùng step tiếp theo khi thông báo chỉ nên gửi **sau khi build thành công**.
- Nếu cần thông báo kể cả khi thất bại, nghiên cứu `after-script` và biến/trạng thái step theo tài liệu hiện hành; vẫn phải kiểm tra exit behavior và bí mật được truyền.
- Nếu muốn gửi nhiều loại thông báo từ một step, xem từng pipe có đang làm hệ thống nhận thông báo trùng với tích hợp Slack sẵn có hay không.
- Khi pipe trả lỗi, step có thể thất bại do lỗi thông báo chứ không phải lỗi build; quyết định rõ đây có phải điều kiện bắt buộc của CI không.

**Tái sử dụng** ở đây nghĩa là cả logic gọi pipe, biến `WEBHOOK_URL` và nội dung message được định nghĩa ở một nơi trong YAML. **Nó không** làm secret có hiệu lực ở mọi branch hoặc mọi PR: các cấp biến và policy bảo mật vẫn quyết định quyền truy cập.

## 11. Biến môi trường, secret và khác biệt parse-time/runtime

### 11.1. Không lưu bí mật trong file YAML

Có nhiều cấp biến trong Bitbucket Pipelines:

- **Workspace variables:** dùng chung trong workspace, phạm vi rộng, cần cân nhắc kỹ.
- **Repository variables:** phục vụ một repository; thường là nơi đặt credential tích hợp repo.
- **Deployment variables:** dành cho từng môi trường triển khai như staging/production.
- **Pipeline variables:** truyền cho một lần chạy theo cơ chế được hỗ trợ.

Theo hướng dẫn Atlassian, khi trùng tên, mức ưu tiên thường theo thứ tự: **Pipeline → Deployment → Repository → Workspace**. Nên xem rõ biến nào đang hiệu lực, nhất là khi một pipe lấy `$API_TOKEN` tại nhiều môi trường.

Đối với secret:

- Đặt dưới dạng **secured variable** hoặc secret manager đã được phê duyệt.
- Không in `env` toàn bộ, không dùng `set -x` khi có lệnh chứa secret.
- Không commit secret vào `bitbucket-pipelines.yml`, script, config hoặc test artifact.
- Không đưa secret vào message của pipe, URL query string hay file artifact.
- Tránh cho code PR không tin cậy chạy với quyền deploy production hoặc token đặc quyền.

### 11.2. Ba khái niệm hay bị nhầm

| Dạng | Ai xử lý? | Công dụng |
| --- | --- | --- |
| `&verify` / `*verify` / `<<:` | **YAML parser** | Tái sử dụng hoặc ghi đè cấu trúc YAML. |
| `$VARIABLE` trong `script` hoặc `variables` của pipe | **Môi trường thực thi/shell hoặc pipe** | Truyền giá trị runtime, thường có thể là secret. |
| `YAML templating` của Bitbucket | **Bước parse-time** theo cú pháp và danh sách biến hỗ trợ | Thay giá trị cấu hình trước khi YAML được parse, khác shell variable. |

Không thử dùng YAML anchor để chứa access token, và không mong `$VAR` tự điều khiển danh sách YAML keys/step ở mọi vị trí. Nếu cần cấu hình động, xem tính năng **YAML templating** chính thức, kiểm tra giới hạn và những loại biến được phép; **secured variables không nên được nội suy vào YAML parse-time** để tránh lộ bí mật.

## 12. Step config và chia sẻ pipeline nhiều repository

### 12.1. `definitions.step-config` là cơ chế khác

Ngoài `definitions.steps` và YAML anchors, Bitbucket Cloud còn có **Step config** để định nghĩa một tập tùy chọn step dùng chung, chẳng hạn image/size, rồi gán bằng `config`:

```yaml
definitions:
  step-config:
    java:
      image: maven:3.9-eclipse-temurin-21
      size: 2x

pipelines:
  default:
    - step:
        config: java
        name: Build
        script:
          - mvn -B -ntp clean verify
    - step:
        config: java
        name: Print Java version
        script:
          - java -version
```

Cơ chế này tái sử dụng **cấu hình môi trường step**, không giống anchor sao chép toàn bộ mapping step. Theo tài liệu `Step options`, merge của Step config ở **top level**; danh sách/block được override sẽ **thay** chứ không tự nối thêm. Kiểm tra tính năng có sẵn trong workspace và schema hiện hành trước khi kết hợp với mẫu YAML cũ.

### 12.2. Anchor không tự chia sẻ giữa các repository

`&verify` chỉ có ý nghĩa trong **cùng tài liệu YAML**. Nếu workspace có 30 repository, copy một anchor đến mỗi repo vẫn để lại 30 bản cấu hình cần duy trì.

Atlassian có tính năng **Share Pipelines Configurations** qua export/import cho repository trong workspace, với điều kiện gói dịch vụ hỗ trợ (tài liệu ghi **Bitbucket Premium** cho export). Khi dùng, cần:

- Xác định repository đóng vai trò nguồn cung cấp pipeline đã được quản trị.
- Xem quyền đọc/truy cập và hạn chế gói trước khi import.
- Chú ý các `definitions.caches`/`services`, image và global settings có thể được lấy từ **repository export** theo quy tắc chính thức, không phải tự động merge với repo import.
- Kiểm tra version của pipeline dùng chung và ảnh hưởng dây chuyền trước khi cập nhật.
- Không coi export/import là cách bỏ qua review, branch restrictions hay secret management.

Bài học này tập trung tái sử dụng **bên trong một `bitbucket-pipelines.yml`**. Chia sẻ xuyên repository là một bài toán quản trị CI rộng hơn và phải xem tài liệu tính năng riêng.

## 13. Những lỗi phổ biến và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/sửa |
| --- | --- | --- |
| YAML báo unknown alias | `*verify` được dùng trước khi khai báo `&verify`, hoặc sai chính tả | Kiểm tra thứ tự khai báo và tên anchor. |
| YAML parse fail tại `<<:` | Thụt dòng sai hoặc anchor không trỏ tới mapping | Sửa cấu trúc `- step:` / `<<: *...` đúng cấp. |
| Pipeline bỏ qua test trên main | Override `script` đã thay toàn bộ danh sách step gốc | Đối chiếu script kế thừa; tách step mới thay vì ghi đè thiếu lệnh. |
| Một nhánh dùng JDK cũ | Copy-paste step cũ, không dùng chung anchor | Gom logic vào một step chung rồi kiểm tra mọi selector. |
| Step được khai báo nhưng không chạy | Chỉ thêm `definitions.steps` mà chưa tham chiếu trong `pipelines` | Thêm `- step: *anchor` vào đúng trigger. |
| Cache được định nghĩa nhưng không dùng | Thiếu `caches: - name` trong step | Bật cache ở step cần dùng. |
| Cache không tăng tốc | Lần đầu cache rỗng, sai path/key hoặc cache đã hết hạn | Xem cache logs và file-based key, không dùng output cũ thay test. |
| Database test không khởi động | Có `definitions.services` nhưng không có `services` trên step | Thêm service vào step, kiểm tra biến và readiness. |
| Artifact JAR biến mất ở step sau | Step container độc lập và chưa khai báo `artifacts` | Khai báo path artifact tại step tạo file. |
| Pipe báo missing variable | Sai tên biến, chưa tạo secured variable hoặc giá trị không có ở ngữ cảnh chạy | Đọc README version pipe và kiểm tra cấp biến/permission. |
| Pipe chạy nhưng gửi thông báo sai nơi | Dùng nhầm workspace/repository/deployment variable | Kiểm tra precedence và xác thực đích bằng môi trường test. |
| Pipe không tìm thấy phiên bản | Tag/version không tồn tại hoặc image registry không truy cập được | Kiểm tra repository chính thức và pin tag hợp lệ. |
| Pipe fail vì quyền | Token thiếu scope, không có quyền dịch vụ đích | Cấp đúng quyền tối thiểu; không nâng workspace Admin vô cớ. |
| PR có hai build tương tự | `branches`/`default` và `pull-requests` cùng khớp | Đối chiếu triggers; điều chỉnh theo chính sách CI. |
| Mọi build pass nhưng PR vẫn không merge được | Thiếu approvals, tasks hoặc merge check khác | Mở PR merge checklist và branch restrictions. |
| Lỗi YAML khác nhau giữa máy và Bitbucket | Linter/parser local khác schema Pipelines | Dùng Bitbucket validator và thử trên feature branch. |
| CI lộ secret qua log | Script debug, pipe input/log hoặc artifact chứa credential | Vô hiệu hóa log nhạy cảm, xoay credential, rà soát quyền và lịch sử. |
| Thay đổi cấu hình chung phá nhiều nhánh | Sửa anchor dùng ở nhiều pipeline mà không kiểm thử đủ | Review tác động, chạy PR tests và kiểm thử develop/main tương ứng. |

## 14. Bài thực hành có hướng dẫn

### 14.1. Bối cảnh

Nhóm quản lý repository Maven `nhom-san-pham/api-service-lab`, có branch `develop`, `main` và PR. Mục tiêu:

1. Tái sử dụng đúng **một step** chạy `mvn clean verify`.
2. Dùng **một custom Maven cache** chung.
3. Đổi **tên hiển thị** cho step trên `main` nhưng không bỏ test.
4. Thêm một step thứ hai trên `main` chỉ ghi thông báo vào log; **không gửi dữ liệu ra ngoài**.
5. Hiểu cách thay step log bằng pipe sau này **nếu** tổ chức đã phê duyệt tích hợp.

### 14.2. Phần A — Cấu hình baseline

Trên repository **thử nghiệm được cấp quyền**, tạo feature branch rồi đặt YAML của **mục 8** vào `bitbucket-pipelines.yml`. Kiểm tra:

- `&verify-java` chỉ được khai báo một lần.
- `*verify-java` được dùng trên PR/develop.
- `<<: *verify-java` ở main chỉ override `name`.
- `maven-deps` định nghĩa path và key, được tham chiếu từ step.
- `&summarize` chạy **sau khi** verify trên main thành công.

Dùng Bitbucket YAML validator và mở PR để người khác review cấu hình.

### 14.3. Phần B — Quan sát tác dụng của override

Thử tạo một bản **YAML riêng trong nhánh thử nghiệm** thay step main như sau:

```yaml
- step:
    <<: *verify-java
    name: Demo wrong script override
    script:
      - echo "Only echo, tests were replaced"
```

**Câu hỏi:** Lệnh Maven `clean verify` còn chạy không? **Đáp án: Không.** Vì `script` được thay cả danh sách. Không dùng bản sai làm pipeline bắt buộc cho `main`; hãy hoàn nguyên ngay sau khi người học đã hiểu và xác minh bằng code review/YAML validator.

### 14.4. Phần C — Đánh giá pipe

Nếu tổ chức cho phép thử tích hợp Slack:

1. Nhờ người có quyền tạo Slack Incoming Webhook trong workspace/channel thử nghiệm.
2. Lưu URL vào `SLACK_WEBHOOK_URL` dưới dạng secured variable, không ghi literal trong YAML.
3. Chọn **pipe version cụ thể** từ README chính thức.
4. Thêm step `&notify-success` theo ví dụ mục 10 vào một **custom pipeline** hoặc branch lab phù hợp.
5. Chạy thử; xác minh chỉ có thông báo **sau step thành công**, không có dữ liệu nhạy cảm.
6. Gỡ cấu hình thử và revoke/rotate URL nếu không còn cần.

Nếu không được phép tích hợp dịch vụ ngoài, chỉ phân tích **cấu trúc YAML, quyền và các biến cần thiết**; bài thực hành vẫn hoàn thành mà không cần gửi thông báo thật.

### 14.5. Câu hỏi thực hành về quyền và vận hành

| Kịch bản | Câu hỏi cần trả lời |
| --- | --- |
| `mvn verify` đổi thành `mvn package` trong anchor | Những nhánh nào chịu ảnh hưởng? Có còn chạy đủ test cần thiết không? |
| Một developer override `script` trên main | Làm sao phát hiện build security scan bị bỏ? |
| Cache `maven-deps` không khớp sau khi đổi `pom.xml` | Những điều gì cần kiểm tra trước khi xóa cache thủ công? |
| Pipe thông báo cần `SLACK_WEBHOOK_URL` | Lưu ở cấp nào để không cấp quyền rộng quá mức? |
| Pipe dùng `:latest` và hôm sau thất bại | Cách chọn version có kiểm soát và kiểm tra thay đổi? |
| Step gọi pipe bị fail trong khi build đã pass | Cần phân biệt lỗi thông báo với lỗi test trong dashboard/PR ra sao? |
| Một lần push PR tạo hai pipeline | Trigger nào đang chồng nhau và merge checks cần job nào? |

### 14.6. Biên bản kết quả

```text
Workspace / repository: [repo thử nghiệm]
Branch / PR: [branch, PR ID]
Image / JDK: [tag hoặc digest, java -version]
Definitions:
  - steps: [anchor names]
  - caches: [cache name, key.files, path]
  - services: [service name hoặc không dùng]
Aliases / overrides: [triggers sử dụng, field override]
Build result: [step status, URL, commit hash]
Tests: [số test, XML report]
Artifacts: [path, có/không]
Pipe: [không dùng / tên pipe và version đã duyệt]
Secrets: [tên biến, không ghi giá trị]
Kết luận: [tái sử dụng đúng/chưa đúng, rủi ro cần sửa]
```

## 15. Câu hỏi tự kiểm tra

1. Khác nhau giữa YAML anchor, `definitions` và pipe là gì?
2. `&build-test` và `*build-test` có tác dụng gì? Có thể dùng anchor trước khi khai báo không?
3. Vì sao `- step: <<: *build-test` cho phép ghi đè tên step?
4. Override `script` có nối thêm lệnh hay thay cả danh sách?
5. Nếu chỉ khai báo `definitions.steps` mà không gọi trong `pipelines`, step có chạy không?
6. `definitions.caches` khác `artifacts` ở điểm nào?
7. Tại sao `definitions.services` không tự khởi chạy database?
8. Pipe được đặt ở đâu trong YAML và phải kiểm tra tài liệu biến đầu vào tại đâu?
9. Vì sao cần pin pipe version thay vì dùng `:latest` trong CI quan trọng?
10. Nếu cần một thông báo **sau khi verify thành công**, nên đặt bước pipe theo thứ tự nào?
11. Nếu cần thông báo khi verify **thất bại**, vì sao step tiếp theo không đủ?
12. Biến secured repository và deployment variables có phạm vi khác nhau ra sao?
13. `definitions.step-config` khác tái sử dụng nguyên step bằng anchor như thế nào?
14. Anchor có tự chia sẻ sang repository khác không? Khi nào cần shared Pipelines configs?
15. Cần kiểm tra gì để biết thay đổi anchor không làm bỏ qua build/scan bắt buộc?

## 16. Checklist hoàn thành

- [ ] Tôi giải thích được phạm vi dùng lại của YAML anchors, definitions và pipes.
- [ ] Tôi viết được `&anchor`, `*alias` và `<<: *anchor` hợp lệ.
- [ ] Tôi biết override `script` sẽ thay danh sách, không tự ghép lệnh.
- [ ] Tôi khai báo được `definitions.steps` và dùng trên branch/PR.
- [ ] Tôi khai báo được `definitions.caches` và tham chiếu trong step.
- [ ] Tôi hiểu services phải được định nghĩa và bật trong step khi dùng.
- [ ] Tôi biết file YAML dùng cho Pipelines nằm ở gốc repository và cần được code review.
- [ ] Tôi biết pipe được gọi trong `script` cùng các `variables` đầu vào.
- [ ] Tôi biết cách xem README/version/chính sách quyền của pipe trước khi dùng.
- [ ] Tôi không đưa token, webhook secret hoặc credential vào YAML, logs hay artifacts.
- [ ] Tôi biết cách phân biệt step tiếp theo với `after-script` khi cần xử lý lỗi.
- [ ] Tôi đã thử nghiệm pipeline Maven tái sử dụng với nhiều trigger trên repo lab.
- [ ] Tôi kiểm tra được cache, artifact, build logs và merge checklist của PR.
- [ ] Tôi hiểu Step config và shared configurations là lựa chọn mở rộng có điều kiện.
- [ ] Tôi có thể giải thích vì sao một thay đổi anchor có thể ảnh hưởng nhiều nhánh.

**Kết luận:** Cấu hình Pipelines nâng cao nên được tái sử dụng có kiểm soát: **YAML anchors** giảm trùng lặp mapping, **`definitions`** quản lý thư viện step/cache/service, và **pipes** đóng gói các tích hợp đã được đánh giá. Giá trị thực sự nằm ở việc **tất cả các nhánh chạy cùng chính sách build/test**, còn việc override, quản lý secrets và phát hành vẫn được review, kiểm chứng và giới hạn quyền như các thay đổi mã nguồn khác.

## Tài liệu tham khảo chính thức

- [YAML anchors — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/yaml-anchors/)
- [Cache, service container, step config, and export pipelines definitions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/cache-and-service-container-definitions/)
- [Bitbucket Pipelines configuration reference — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/)
- [Step options — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Caches — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/cache-dependencies/)
- [Databases and service containers — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/databases-and-service-containers/)
- [Use pipes in Bitbucket Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-pipes-in-bitbucket-pipelines/)
- [What are pipes? — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/what-are-pipes/)
- [Advanced techniques for writing pipes — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/advanced-techniques-for-writing-pipes/)
- [Variables and secrets — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Share Pipelines Configurations — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/share-pipelines-configurations/)
- [YAML templating — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/yaml-templating/)
- [Slack notification example via Pipes — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/how-to-send-custom-data-generated-from-bitbucket-pipelines-to-slack/)
