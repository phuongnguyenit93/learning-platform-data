# Kiểm tra release bất biến và snapshot theo chính sách

Trong chuỗi build và phát hành, cùng một tọa độ artifact phải có ý nghĩa ổn định đối với mọi máy build và môi trường triển khai. Một release đã được kiểm thử và đưa vào production cần tiếp tục trả về đúng nội dung đã phê duyệt. Ngược lại, một phiên bản SNAPSHOT thường đại diện cho trạng thái phát triển có thể thay đổi theo từng lần build.

Sonatype Nexus Repository hỗ trợ phân tách hai luồng này bằng Maven **Version Policy** và **Deployment Policy** trên hosted repository. Việc cấu hình đúng hai chính sách, quyền truy cập và quy trình CI/CD giúp ngăn ghi đè release, quản lý cập nhật SNAPSHOT có kiểm soát và giữ cho môi trường production chỉ nhận artifact đã được xác minh.

Bài học này tập trung vào Maven repository trong Nexus Repository 3. Các khái niệm Version Policy và cách phân biệt release/SNAPSHOT ở đây không phải cấu hình chung cho npm hoặc Docker; các định dạng đó có quy tắc version và cơ chế ghi nhận riêng.

Sau bài học, người học có thể:

- Giải thích vì sao release cần bất biến còn SNAPSHOT được phép thay đổi.
- Phân biệt Version Policy với Deployment Policy trong Nexus.
- Cấu hình hosted repository cho release và snapshot theo mục đích sử dụng.
- Kiểm tra artifact và dependency trước khi phát hành.
- Thiết kế quy trình CI/CD để kiểm thử, xác minh và promote release.
- Kiểm soát quyền ghi, quyền xóa và cleanup để bảo vệ artifact production.

## 1. Release và SNAPSHOT khác nhau như thế nào?

### 1.1. Release là phiên bản ổn định

Một Maven release có version không kết thúc bằng hậu tố `-SNAPSHOT`, ví dụ:

~~~text
com.acme:payment-api:2.4.0
com.acme:payment-api:2.4.1
com.acme:payment-api:3.0.0
~~~

Sau khi phát hành, cùng một tọa độ GAV (groupId, artifactId, version) phải luôn đại diện cho cùng một nội dung. Nếu `com.acme:payment-api:2.4.0` đã được kiểm thử và triển khai, lần tải tiếp theo phải nhận đúng JAR, POM và các metadata liên quan đã được phê duyệt.

Nếu một nhóm build tải `2.4.0` hôm nay nhưng ngày mai nhận một JAR khác với cùng tọa độ, khả năng tái lập build sẽ mất. Các hệ thống có thể tạo ra kết quả khác nhau dù POM không thay đổi. Việc điều tra sự cố cũng khó hơn vì version không còn chỉ ra duy nhất một bộ nội dung.

Vì vậy, release cần một quy tắc bất biến: sau khi tọa độ đã được publish, không thay byte của artifact hoặc POM dưới cùng version. Nếu cần sửa lỗi, phát hành version mới, chẳng hạn `2.4.1`.

### 1.2. SNAPSHOT là phiên bản phát triển

Một SNAPSHOT thường có hậu tố `-SNAPSHOT`, ví dụ:

~~~text
com.acme:payment-api:2.5.0-SNAPSHOT
~~~

Nó đại diện cho trạng thái đang phát triển. Nhiều lần build có thể publish cùng base version này khi mã nguồn thay đổi. Maven và repository manager dùng metadata để ánh xạ base version sang bản triển khai thực tế có timestamp và build number, ví dụ:

~~~text
payment-api-2.5.0-20261130.103015-4.jar
payment-api-2.5.0-20261130.151822-5.jar
~~~

Maven client vẫn khai báo dependency bằng `2.5.0-SNAPSHOT`; metadata giúp tìm bản SNAPSHOT mới nhất phù hợp. Do đó, SNAPSHOT không mang cam kết ổn định như release. Hai lần build ở hai thời điểm có thể nhận hai nội dung khác nhau dù chuỗi version trong POM giống nhau.

SNAPSHOT phù hợp cho tích hợp liên tục, kiểm thử giữa các nhánh phát triển hoặc chia sẻ bản build chưa phát hành. Không nên dùng SNAPSHOT làm dependency trực tiếp cho production nếu tổ chức yêu cầu khả năng tái lập và truy vết chính xác.

### 1.3. So sánh

| Tiêu chí | Release | SNAPSHOT |
|---|---|---|
| Ví dụ version | `2.4.0` | `2.5.0-SNAPSHOT` |
| Mục đích | Phát hành ổn định | Phát triển và kiểm thử liên tục |
| Nội dung theo cùng tọa độ | Phải giữ nguyên | Có thể cập nhật qua các lần deploy |
| Metadata Maven | Liệt kê phiên bản release | Theo dõi timestamp/build number và bản SNAPSHOT hiện tại |
| Chính sách ghi | Chặn redeploy sau khi publish | Cho phép cập nhật theo quy trình snapshot |
| Consumer phù hợp | Build tái lập, UAT đã chốt, production | Nhánh phát triển, CI và môi trường thử nghiệm |

## 2. Phân biệt Version Policy và Deployment Policy

Hai chính sách này giải quyết hai câu hỏi khác nhau. Version Policy xác định repository chấp nhận loại version nào. Deployment Policy quyết định client có thể ghi component vào hosted repository ra sao.

### 2.1. Maven Version Policy

Nexus Repository cung cấp ba lựa chọn:

| Version Policy | Ý nghĩa | Ví dụ |
|---|---|---|
| **Release** | Chỉ dành cho version release | `2.4.0` |
| **Snapshot** | Dành cho version SNAPSHOT | `2.5.0-SNAPSHOT` |
| **Mixed** | Chấp nhận cả release và SNAPSHOT | Cả hai dạng trên |

Version Policy là cấu hình Maven-specific. Nếu pipeline gửi `2.5.0-SNAPSHOT` vào hosted repository có policy Release, request có thể bị từ chối do version không phù hợp. Tương tự, một repository Snapshot không phải nơi nhận release version thông thường.

Có thể dùng Mixed khi thực sự cần chứa cả hai loại version trong một repository, nhưng cách này làm ranh giới giữa phát triển và phát hành kém rõ ràng hơn. Trong hệ thống có nhiều nhóm và nhiều cấp môi trường, tách repository Release và Snapshot thường giúp áp dụng quyền, cleanup và quy trình publish chính xác hơn.

### 2.2. Deployment Policy

Deployment Policy điều khiển việc deploy component vào hosted repository:

| Deployment Policy | Hành vi |
|---|---|
| **Disable redeploy** | Mặc định. Một component chỉ được deploy một lần; lần deploy lại cùng component sẽ bị từ chối. |
| **Allow redeploy** | Cho phép deploy và ghi đè component hiện có khi deploy lại cùng component. |
| **Read-only** | Không cho phép deploy vào repository. |

Deployment Policy không thay thế Version Policy. Ví dụ, repository có Version Policy Release và Deployment Policy Allow redeploy vẫn chấp nhận loại version release nhưng cho phép ghi đè component đã tồn tại. Ngược lại, Version Policy Snapshot không tự quyết định component có được ghi đè hay không.

Đối với release, cấu hình phù hợp thường là **Version Policy = Release** và **Deployment Policy = Disable redeploy**. Sau khi hoàn tất promote, có thể chuyển repository production sang Read-only nếu quy trình phát hành yêu cầu khóa ghi.

Đối với snapshot, chọn Version Policy = Snapshot. Deployment Policy phải phản ánh cách pipeline hoạt động: nếu pipeline chỉ tạo các timestamped snapshot mới, không nên tự động bật ghi đè chỉ vì đây là SNAPSHOT. Chỉ dùng Allow redeploy khi quy trình thực sự cần ghi lại cùng component path, giới hạn quyền publisher và kiểm thử với Maven client cùng phiên bản Nexus đang vận hành.

## 3. Thiết kế hosted repository cho release và snapshot

Một cách tổ chức thường dùng là tạo hai hosted repository Maven riêng:

| Repository ví dụ | Version Policy | Deployment Policy khởi điểm | Mục đích |
|---|---|---|---|
| `maven-releases` | Release | Disable redeploy | Lưu release nội bộ đã được xác minh |
| `maven-snapshots` | Snapshot | Disable redeploy hoặc Allow redeploy theo luồng publish | Lưu bản build đang phát triển |

Tên repository chỉ là ví dụ. Khi cấu hình trong môi trường thực tế, dùng tên và endpoint đã được quản trị viên thống nhất.

### 3.1. Cấu hình trong Nexus

Thực hiện trên giao diện quản trị:

1. Mở **Settings → Repositories**.
2. Chọn tạo hosted repository theo Maven 2 format hoặc mở repository cần chỉnh sửa.
3. Đặt tên phân biệt rõ release và snapshot.
4. Chọn Blob Store phù hợp.
5. Chọn **Version Policy** là Release hoặc Snapshot.
6. Chọn **Deployment Policy** theo quy trình publish.
7. Giữ Layout Policy là Strict nếu client tuân thủ Maven repository layout chuẩn.
8. Lưu repository và kiểm tra URL hiển thị.

Với release repository, kiểm tra kỹ Deployment Policy đang là Disable redeploy. Với snapshot repository, ghi rõ ai được publish và trong trường hợp nào được phép redeploy.

### 3.2. Cấu hình Maven deploy

Trong `pom.xml`, khai báo đích deploy riêng cho release và SNAPSHOT:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.com/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

Trong `settings.xml`, khai báo thông tin xác thực có ID trùng với ID trong `distributionManagement`:

~~~xml
<settings>
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_RELEASE_TOKEN}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_SNAPSHOT_TOKEN}</password>
    </server>
  </servers>
</settings>
~~~

Credential được cấp qua secret của CI/CD. Không commit token hoặc mật khẩu vào Git, POM, log build hay file cấu hình được chia sẻ công khai. Có thể dùng tài khoản riêng cho publish snapshot và release để tách quyền.

Maven chọn đích deploy dựa trên version của project: version kết thúc bằng `-SNAPSHOT` dùng `snapshotRepository`; version release dùng `repository`. Cần xác minh effective POM và log deploy nếu dự án có profile hoặc cấu hình kế thừa.

## 4. Quy trình kiểm chứng release trước khi publish

Không nên dùng thao tác deploy thành công làm bằng chứng duy nhất rằng release hợp lệ. Pipeline cần kiểm tra version, source, dependency, nội dung artifact và khả năng tải lại từ Nexus.

### Bước 1: Chốt source và version

- Build từ commit đã được review và merge.
- Tạo tag source control tương ứng với version phát hành.
- Xác nhận POM của tất cả module dùng version release, không còn hậu tố `-SNAPSHOT`.
- Xác định version là duy nhất và chưa tồn tại trong release repository.
- Ghi nhận commit hash, build ID và pipeline run ID.

Ví dụ, dự án chuẩn bị phát hành `2.4.0` từ nhánh đã chốt. Không publish `2.4.0` nếu source vẫn đang mang version `2.4.0-SNAPSHOT` hoặc còn dependency nội bộ SNAPSHOT ngoài chính sách cho phép.

### Bước 2: Kiểm tra dependency

Kiểm tra dependency tree và POM hiệu lực để phát hiện dependency SNAPSHOT hoặc repository không được phép:

~~~bash
mvn -B -ntp help:effective-pom
mvn -B -ntp dependency:tree
mvn -B -ntp clean verify
~~~

Lệnh `dependency:tree` giúp rà soát dependency mà project phân giải. Với multi-module hoặc profile khác nhau, cần chạy kiểm tra trong đúng profile và trên toàn bộ module. Cũng xem xét plugin và build extension được sử dụng trong pipeline.

Nếu chính sách production không chấp nhận dependency SNAPSHOT, pipeline phải thất bại khi phát hiện chúng. Maven Release Plugin cũng có bước kiểm tra các SNAPSHOT dependency trong quy trình prepare release; cấu hình và phiên bản plugin cần được quản lý thống nhất.

### Bước 3: Publish vào repository phát hành

Sau khi kiểm thử đạt, chạy deploy bằng credential chỉ có quyền publish vào repository release phù hợp:

~~~bash
mvn -B -ntp deploy
~~~

Trước khi chạy, xác nhận effective POM cho biết đích release là `maven-releases`. Không để pipeline release sử dụng token snapshot có quyền ghi rộng hoặc trỏ nhầm sang repository Mixed.

Nếu Nexus từ chối vì component đã tồn tại, dừng pipeline và kiểm tra version. Không đổi Deployment Policy sang Allow redeploy chỉ để vượt qua lỗi. Một version release đã có nội dung cần được xem là đã sử dụng; nếu nội dung mới khác, tạo version mới hoặc thực hiện quy trình sửa lỗi đã được phê duyệt.

### Bước 4: Tải lại và xác minh nội dung

Sau khi deploy:

1. Mở component trong Nexus và xác nhận tọa độ GAV, repository và thời điểm publish.
2. Tải POM và artifact qua endpoint mà consumer sẽ sử dụng.
3. Tính SHA-256 của artifact vừa tải và so sánh với file đầu ra đã được pipeline tạo.
4. Kiểm tra POM, classifier, extension và các file đi kèm.
5. Chạy một build thử chỉ đọc từ endpoint release hoặc group production.
6. Ghi lại hash, URL, version, commit hash và build ID trong báo cáo phát hành.

Ví dụ tính hash:

~~~bash
sha256sum target/payment-api-2.4.0.jar
sha256sum /tmp/payment-api-2.4.0.jar
~~~

Hai giá trị cần trùng nhau. Nếu không trùng, giữ lại log và artifact ở cả hai phía, kiểm tra URL, proxy, group và nội dung đã publish trước khi cho phép triển khai.

## 5. Quy trình publish và quản lý SNAPSHOT

Snapshot repository dành cho bản build phát triển. Pipeline thường publish sau khi commit được tích hợp và các kiểm thử cần thiết đã đạt.

### 5.1. Publish SNAPSHOT

Một version phát triển có thể khai báo:

~~~xml
<version>2.5.0-SNAPSHOT</version>
~~~

Khi pipeline deploy, Maven tạo bản snapshot có timestamp/build number và cập nhật metadata. Consumer vẫn tham chiếu `2.5.0-SNAPSHOT`, nhưng nội dung có thể thay đổi sau lần publish tiếp theo.

Các thực hành cần duy trì:

- Dùng snapshot repository riêng, không dùng release repository.
- Giới hạn quyền publish cho CI của nhánh phát triển hoặc nhóm được chỉ định.
- Không dùng SNAPSHOT làm đầu vào production nếu yêu cầu phát hành đòi hỏi version bất biến.
- Kiểm tra metadata và artifact timestamped sau khi deploy.
- Dùng cleanup policy phù hợp để loại bỏ snapshot cũ theo tuổi hoặc vòng đời.
- Tránh nhiều pipeline cùng ghi vào một SNAPSHOT nếu không có cơ chế điều phối.

### 5.2. Cấu hình cập nhật của Maven client

Trong Maven repository policy, có thể bật hoặc tắt việc resolve release và snapshot riêng biệt. `updatePolicy` quy định thời điểm Maven kiểm tra cập nhật metadata:

| Giá trị | Ý nghĩa |
|---|---|
| `always` | Kiểm tra mỗi lần cần resolve |
| `daily` | Kiểm tra mỗi ngày (mặc định) |
| `interval:X` | Kiểm tra theo chu kỳ X phút |
| `never` | Không chủ động kiểm tra cập nhật theo policy |

Ví dụ profile dành cho snapshot:

~~~xml
<repositories>
  <repository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.com/repository/maven-snapshots/</url>
    <releases>
      <enabled>false</enabled>
    </releases>
    <snapshots>
      <enabled>true</enabled>
      <updatePolicy>always</updatePolicy>
      <checksumPolicy>fail</checksumPolicy>
    </snapshots>
  </repository>
</repositories>
~~~

Cờ `-U` khi chạy Maven có thể buộc kiểm tra release bị thiếu và SNAPSHOT cập nhật trên remote:

~~~bash
mvn -U -B -ntp verify
~~~

Cần phân biệt updatePolicy của Maven client với cache age trên Nexus proxy. Maven kiểm tra lại không có nghĩa Nexus luôn truy vấn upstream ngay lập tức nếu proxy vẫn còn metadata hợp lệ trong cache.

### 5.3. Retention cho SNAPSHOT

Snapshot repository có thể phát sinh nhiều timestamped build cho cùng base version. Nếu giữ tất cả vô thời hạn, dung lượng blob store sẽ tăng nhanh.

Hãy thiết kế cleanup policy theo nhu cầu:

- Giữ các SNAPSHOT mới nhất cần cho nhánh phát triển đang hoạt động.
- Xóa SNAPSHOT cũ hơn thời hạn mà team đã thống nhất.
- Giữ các bản đang được UAT hoặc pipeline khác tham chiếu.
- Không áp dụng chính sách xóa snapshot lên release repository.
- Preview danh sách component bị ảnh hưởng trước khi chạy cleanup task.

Cleanup là cơ chế quản lý vòng đời và dung lượng. Nó không thay thế Deployment Policy và cũng không chứng minh release đã bất biến.

## 6. Tách môi trường bằng staging và promotion

Một quy trình release có thể dùng các hosted repository riêng cho từng giai đoạn:

~~~mermaid
flowchart LR
    C["CI build"] --> D["maven-dev-hosted"]
    D --> T["Kiểm thử / xác minh"]
    T --> U["maven-uat-hosted"]
    U --> P["Phê duyệt phát hành"]
    P --> R["maven-prod-hosted"]
    R --> G["maven-prod group"]
    G --> X["Consumer / Production"]
~~~

Group repository cung cấp endpoint đọc cho từng môi trường. Hosted repository nhận artifact hoặc là nguồn đích của thao tác move/promotion. CI/CD điều phối kiểm thử, tag build và chuyển artifact khi các gate đạt.

Trong Nexus Repository, Staging/Build Promotion hỗ trợ di chuyển component giữa các hosted repository thông qua REST API và tag. Cần lưu ý:

- Chỉ chuyển giữa repository có cùng Version Policy.
- Không thể chuyển trực tiếp một SNAPSHOT từ repository Snapshot sang repository Release bằng staging move.
- Nếu muốn phát hành từ một bản phát triển, phải tạo version release mới và thực hiện quy trình release từ source đã chốt.
- Staging/Build Promotion chỉ khả dụng với các entitlement Nexus phù hợp; xác minh license và phiên bản đang sử dụng.
- Quyền thực hiện move cần quyền xóa ở repository nguồn và quyền thêm ở repository đích.

Với Maven, có thể dùng endpoint staging move:

~~~text
POST /service/rest/v1/staging/move/{repository}
~~~

Pipeline nên chọn chính xác component hoặc tag build, kiểm tra phản hồi API và xác minh nội dung ở repository đích sau promotion. Không coi HTTP thành công là bằng chứng cuối cùng; cần đọc lại component và so sánh hash.

Sau khi release đã được promote vào production repository, có thể khóa ghi bằng Deployment Policy Read-only và chỉ cấp quyền đọc cho consumer. Việc chuyển sang Read-only cần phù hợp với quy trình vận hành và quyền quản trị của tổ chức.

## 7. Bảo vệ release khỏi ghi đè và xóa nhầm

Disable redeploy giúp ngăn deploy lại cùng component, nhưng chưa phải toàn bộ cơ chế bảo vệ release.

### 7.1. Tách quyền publisher và consumer

Thiết kế role theo nhiệm vụ:

| Vai trò | Quyền gợi ý |
|---|---|
| Developer | Đọc group và publish SNAPSHOT vào repository phát triển được chỉ định |
| CI snapshot publisher | Deploy vào snapshot hosted; không xóa release |
| CI release publisher | Deploy release theo pipeline được phê duyệt; không có quyền xóa component production |
| Release manager | Thực hiện gate và promotion theo quy trình; có quyền bổ sung khi được phê duyệt |
| Consumer | Chỉ đọc từ group hoặc repository production |
| Repository administrator | Quản lý repository, policy và tác vụ; dùng tài khoản quản trị riêng |

Nguyên tắc quyền tối thiểu giúp giảm khả năng một token CI bị lộ có thể thay đổi hoặc xóa artifact đã phát hành. Tách credential theo repository và mục đích; luân chuyển token và theo dõi audit log.

### 7.2. Kiểm soát quyền xóa và cleanup

Disable redeploy chỉ ngăn việc upload lại component đã có. Người có quyền delete hoặc tác vụ cleanup phù hợp vẫn có thể xóa artifact. Vì vậy:

- Hạn chế quyền delete trên release repository.
- Không gắn cleanup policy xóa release đang được production sử dụng.
- Preview cleanup policy và kiểm tra điều kiện giữ lại trước khi chạy.
- Theo dõi audit log cho hành động deploy, delete, thay đổi repository và policy.
- Duy trì backup và quy trình phục hồi theo yêu cầu lưu giữ artifact.

Nếu tổ chức cần bảo vệ lâu dài các bản phát hành, cân nhắc kho lưu trữ hoặc bản sao bất biến ở tầng storage/backup theo chính sách quản trị dữ liệu.

## 8. Tình huống thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Deploy `2.4.0` lần thứ hai bị từ chối | Release repository đang Disable redeploy và version đã tồn tại | Kiểm tra nội dung đã publish; nếu cần sửa, tạo version mới. |
| Deploy `2.5.0-SNAPSHOT` vào release repo bị từ chối | Version Policy Release không nhận SNAPSHOT | Sửa `distributionManagement` hoặc version dự án để dùng đúng snapshot repository. |
| Deploy version release vào snapshot repo bị từ chối | Version Policy Snapshot không nhận release | Dùng release hosted repository đúng policy. |
| Pipeline snapshot bị lỗi ghi component | Deployment Policy, quyền publisher hoặc xung đột deploy | Kiểm tra log deploy, version policy, deployment policy và việc nhiều pipeline ghi cùng tọa độ. |
| Consumer production tải được SNAPSHOT | Group production có chứa snapshot repository hoặc POM production tham chiếu SNAPSHOT | Rà soát group membership, dependency tree và policy release gate. |
| Release repository có component bị thay đổi | Allow redeploy, quyền upload rộng hoặc quy trình quản trị chưa chặt | Khóa ghi, kiểm tra audit log và hash, đánh giá phạm vi ảnh hưởng, phát hành version mới nếu cần. |
| Release đã được publish nhưng biến mất | Quyền delete hoặc cleanup policy tác động tới component | Kiểm tra task log, audit log, cleanup preview và phương án restore. |
| Staging move từ snapshot sang release thất bại | Hai repository khác Version Policy | Tạo version release mới từ source đã chốt; staging move giữa các repository cùng policy. |

## 9. Checklist kiểm chứng release và SNAPSHOT

Trước khi cho phép pipeline sử dụng artifact, xác nhận các điểm sau.

**Release**

- [ ] POM của toàn bộ module dùng version không có hậu tố `-SNAPSHOT`.
- [ ] Dependency production không chứa SNAPSHOT ngoài ngoại lệ được phê duyệt.
- [ ] Release repository có Version Policy = Release.
- [ ] Deployment Policy = Disable redeploy hoặc Read-only sau khi khóa phát hành.
- [ ] Version chưa tồn tại hoặc đã được xác định rõ là bản phát hành duy nhất.
- [ ] Artifact, POM, classifier và extension đã được tải lại và xác minh hash.
- [ ] Commit hash, build ID, version và kết quả kiểm thử được lưu cùng release record.
- [ ] Tài khoản CI không có quyền xóa artifact production.

**SNAPSHOT**

- [ ] POM dùng version kết thúc bằng `-SNAPSHOT`.
- [ ] Snapshot repository có Version Policy = Snapshot.
- [ ] Deployment Policy phù hợp với cách Maven deploy và nhu cầu cập nhật của nhóm.
- [ ] Metadata timestamp/build number trỏ tới các asset tồn tại.
- [ ] Maven client có updatePolicy phù hợp với yêu cầu freshness.
- [ ] Cleanup policy giữ đủ các bản đang được CI/UAT sử dụng.
- [ ] Production group và release gate không cho dependency SNAPSHOT đi vào phát hành.

## 10. Tài liệu tham khảo

- [Sonatype: Maven Repositories](https://help.sonatype.com/en/maven-repositories.html) — release và snapshot repository, Version Policy, Maven layout và cách Maven xử lý SNAPSHOT.
- [Sonatype: Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — Version Policy, Deployment Policy, Disable redeploy, Allow redeploy và Read-only.
- [Sonatype: Staging](https://help.sonatype.com/en/staging.html) — quy trình staging, promotion, giới hạn chuyển giữa các repository có version policy khác nhau.
- [Sonatype: Staging Concepts](https://help.sonatype.com/en/staging-concepts.html) — thiết kế lifecycle repository, tagging và promotion qua CI/CD.
- [Apache Maven: Naming Conventions](https://maven.apache.org/guides/mini/guide-naming-conventions.html) — quy ước version và ý nghĩa của SNAPSHOT.
- [Apache Maven: Settings Reference](https://maven.apache.org/settings.html) — repository release/snapshot, updatePolicy và checksumPolicy.
- [Apache Maven Release Plugin: Prepare a Release](https://maven.apache.org/maven-release/maven-release-plugin/usage/prepare-release.html) — các bước chuẩn bị release, kiểm tra SNAPSHOT dependency, tag source và tăng version phát triển.

