# Xử lý release bị từ chối ghi đè hoặc sai version policy

Trong chuỗi build và phát hành, Sonatype Nexus Repository tiếp nhận artifact từ CI/CD, lưu trữ phiên bản đã phát hành và cung cấp chúng cho các nhóm phát triển. Với module `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`, người vận hành cần hiểu vì sao một lần deploy bị từ chối trước khi thay đổi cấu hình repository. Hai nguyên nhân thường gặp là artifact được gửi tới repository có **Version Policy** không phù hợp, hoặc repository đã có artifact cùng phiên bản và **Deployment Policy** đang chặn redeploy.

Hai chính sách này giải quyết hai vấn đề khác nhau. Version Policy xác định loại version mà repository Maven chấp nhận; Deployment Policy kiểm soát việc ghi component đã tồn tại trong hosted repository. Đổi nhầm chính sách có thể che lỗi cấu hình và làm giảm tính tin cậy của artifact đã phát hành.

## 1. Phân biệt Version Policy và Deployment Policy

### Version Policy của Maven

Version Policy là thuộc tính của repository định dạng Maven 2. Nexus hỗ trợ ba lựa chọn:

| Giá trị | Version được chấp nhận | Mục đích |
|---|---|---|
| `Release` | Version không kết thúc bằng `-SNAPSHOT`, ví dụ `2.4.0` | Lưu bản phát hành ổn định. |
| `Snapshot` | Version kết thúc bằng `-SNAPSHOT`, ví dụ `2.5.0-SNAPSHOT` | Lưu bản build đang phát triển và có thể được cập nhật qua các lần deploy snapshot. |
| `Mixed` | Cả release và snapshot | Dùng khi có lý do vận hành rõ ràng để lưu cả hai loại trong cùng một repository. |

Nexus kiểm tra loại version khi nhận request. Nếu một version `2.5.0-SNAPSHOT` được gửi vào repository có policy `Release`, request có thể bị trả về HTTP 400 với thông báo dạng `Repository version policy: RELEASE does not allow metadata in path ...`. Chiều ngược lại, một version release gửi vào repository chỉ nhận snapshot cũng bị từ chối.

Trong Maven, hậu tố `-SNAPSHOT` là dấu hiệu để Maven và repository manager xử lý version phát triển. Một version như `2.5.0-rc.1` không tự động là Maven snapshot; version chỉ được xử lý theo snapshot policy khi kết thúc bằng `-SNAPSHOT`. Khi deploy `2.5.0-SNAPSHOT`, Maven tạo các tên asset snapshot duy nhất có timestamp và số thứ tự, đồng thời cập nhật metadata để client vẫn yêu cầu bằng version `2.5.0-SNAPSHOT`. Ví dụ một bản cụ thể có thể mang dạng `2.5.0-20261130.110500-3`. Các lần build sau có thể tạo timestamp khác mà không phải ghi đè cùng một file snapshot cụ thể.

### Deployment Policy của hosted repository

Deployment Policy kiểm soát việc client có được ghi component vào hosted repository hay không. Nexus có ba lựa chọn:

| Giá trị | Hành vi |
|---|---|
| `Disable redeploy` | Mặc định. Một component chỉ được deploy một lần; lần deploy lại cùng component sẽ bị từ chối. |
| `Allow redeploy` | Cho phép deploy lại và ghi đè component đã tồn tại. |
| `Read-only` | Không cho phép deploy component mới hoặc deploy lại. |

Chính sách này áp dụng cho hosted repository. Với Maven, cùng một tọa độ `groupId:artifactId:version` xác định một component. Ví dụ `com.acme:payment-client:2.4.0` phải tiếp tục đại diện cho cùng một nội dung sau khi đã phát hành. `Disable redeploy` giúp bảo vệ tính bất biến đó, tránh trường hợp hai build khác nhau cùng phát hành dưới một version và các máy CI hoặc developer nhận được nội dung khác nhau từ cache.

**Không nhầm lẫn:** nếu version snapshot bị gửi nhầm vào repository release thì cần sửa đường đi hoặc version; bật `Allow redeploy` không giải quyết được Version Policy mismatch. Nếu release đã tồn tại và repository chặn cập nhật thì cần xử lý trùng component; đổi Version Policy sang `Mixed` cũng không mở quyền ghi đè.

## 2. Thiết kế repository Maven cho release và snapshot

Một cấu hình phổ biến tách hai hosted repository:

```text
maven-releases (hosted)
  Version Policy: Release
  Deployment Policy: Disable redeploy

maven-snapshots (hosted)
  Version Policy: Snapshot
  Deployment Policy: theo chính sách của môi trường

maven-public (group)
  Members: maven-releases, maven-snapshots, maven-central
  Dùng để resolve dependency
```

Repository group thường cung cấp một URL thống nhất để client tải dependency. Maven nên deploy trực tiếp tới hosted repository tương ứng với loại version. Không cấu hình `distributionManagement` trỏ vào group đọc dependency nếu mục đích là publish Maven artifact.

Trong `pom.xml`, khai báo endpoint release và snapshot riêng:

```xml
<project>
  <version>2.5.0-SNAPSHOT</version>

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
</project>
```

Maven chọn `<snapshotRepository>` khi version của project kết thúc bằng `-SNAPSHOT`; các version release dùng `<repository>`. Giá trị `id` phải khớp với `id` trong phần `servers` của `settings.xml`:

```xml
<settings>
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>CI_SECRET_NEXUS_RELEASE_USER</username>
      <password>CI_SECRET_NEXUS_RELEASE_TOKEN</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>CI_SECRET_NEXUS_SNAPSHOT_USER</username>
      <password>CI_SECRET_NEXUS_SNAPSHOT_TOKEN</password>
    </server>
  </servers>
</settings>
```

Các chuỗi `CI_SECRET_...` là placeholder: CI cần tạo hoặc cung cấp `settings.xml` tạm từ secret store trước khi chạy Maven. Không commit mật khẩu/token thật vào source control và không đưa chúng vào log pipeline.

Nếu tổ chức chủ động dùng một Maven repository `Mixed`, cần ghi rõ lý do, người sở hữu và endpoint deploy. Sonatype khuyến nghị dùng group riêng cho các loại policy `Release` và `Snapshot`, tránh một repository `Mixed` chứa cả hai loại khi có thể tách riêng. Cách tách giúp cấu hình endpoint, quyền deploy và quy trình phát hành rõ ràng hơn.

## 3. Chẩn đoán lỗi Version Policy mismatch

Thông báo thường gặp có dạng:

```text
HTTP 400
Repository version policy: RELEASE does not allow metadata in path:
com/acme/payment-client/2.5.0-SNAPSHOT/maven-metadata.xml
```

Thông báo cho biết request đang mang nội dung snapshot nhưng repository đích chỉ chấp nhận release. Với trường hợp ngược lại, nội dung lỗi sẽ chỉ ra repository policy `SNAPSHOT` không chấp nhận version release.

Kiểm tra theo thứ tự sau:

1. **Xác định version Maven thực sự deploy.** Đọc `project.version` trong effective POM, kể cả khi version được tạo từ parent POM, profile hoặc property như `${revision}`. Không chỉ nhìn version trong một file `pom.xml` con.
2. **Xác định endpoint cuối cùng.** Kiểm tra URL trong `distributionManagement` sau khi Maven hợp nhất cấu hình. Xác nhận URL là hosted repository mong muốn, đúng tên repository và đúng môi trường dev, staging hoặc production.
3. **Đối chiếu Version Policy.** Mở hosted repository trong Nexus và kiểm tra phần Maven 2. So sánh policy với hậu tố version đang deploy.
4. **Kiểm tra cấu hình module đa dự án.** Một module con có thể kế thừa `distributionManagement` hoặc version từ parent nhưng pipeline lại ghi đè bằng profile hoặc tham số `-D`. Kiểm tra cả module thực sự bị lỗi.
5. **Sửa nơi định tuyến.** Nếu version kết thúc bằng `-SNAPSHOT`, gửi đến snapshot repository. Nếu đây là release, dùng release repository và version phát hành hợp lệ. Chỉ dùng `Mixed` khi yêu cầu lưu chung là có chủ đích và được chấp thuận.

Có thể dùng các lệnh sau trong workspace build để xác định version và cấu hình Maven đã hợp nhất:

```bash
# In version thực tế của project
mvn help:evaluate -Dexpression=project.version -q -DforceStdout

# Ghi effective POM để kiểm tra distributionManagement và cấu hình kế thừa
mvn help:effective-pom -Doutput=target/effective-pom.xml

# Thực hiện deploy sau khi đã xác nhận version và endpoint
mvn deploy
```

Đối với pipeline truyền version bằng tham số như `-Drevision=2.5.0-SNAPSHOT`, hãy chạy bước kiểm tra với đúng tham số của job phát hành. Effective POM cần được xem xét trước khi deploy; không chia sẻ file cấu hình đã làm lộ thông tin nhạy cảm.

## 4. Chẩn đoán lỗi redeploy bị từ chối

Một request có thể trả về lỗi dạng:

```text
HTTP 400
Repository does not allow updating assets
```

Ở các phiên bản mới, nội dung phản hồi có thể nói rõ redeployment không được phép trong repository. Nguyên nhân thường là component hoặc asset đã tồn tại trong hosted repository và Deployment Policy đang đặt `Disable redeploy`.

Ví dụ, pipeline đã deploy `com.acme:payment-client:2.4.0`, sau đó job retry cùng version nhưng JAR được build lại từ commit khác. Nexus từ chối lần ghi thứ hai. Đây là hành vi bảo vệ tính nhất quán của release, không nhất thiết là lỗi lưu trữ.

### Kiểm tra repository và component

1. Mở **Settings → Repository → Repositories** và chọn đúng hosted repository trong phản hồi lỗi.
2. Kiểm tra **Deployment Policy** là `Disable redeploy`, `Allow redeploy` hay `Read-only`.
3. Tìm component theo tọa độ Maven `groupId`, `artifactId`, `version`; kiểm tra các asset đi kèm như POM, JAR, classifier, checksum và metadata.
4. So sánh checksum của asset trong Nexus với file pipeline định deploy. Không kết luận lần deploy trước thành công đầy đủ chỉ vì đã tìm thấy một file cùng tên.
5. Đối chiếu thời điểm deploy, build ID, commit và log của job trước. Một lần deploy có thể đã ghi một số asset rồi thất bại khi ghi asset tiếp theo; lần retry sẽ gặp các asset đã tồn tại.

### Chọn cách khắc phục phù hợp

| Tình huống | Cách xử lý |
|---|---|
| Release đã được phát hành đầy đủ, nội dung đúng | Giữ nguyên artifact. Nếu job chỉ retry do mất phản hồi, xác minh đủ asset và checksum rồi xử lý trạng thái job theo quy trình CI của tổ chức. |
| Release đã tồn tại nhưng cần sửa code hoặc nội dung | Tăng version và phát hành version mới, ví dụ từ `2.4.0` lên `2.4.1`. |
| Một lần deploy thất bại giữa chừng, component thiếu asset | Kiểm tra chính xác những asset đã được tạo. Quản trị viên thực hiện quy trình dọn component có kiểm soát, sau đó deploy lại; không xóa file trực tiếp trong blob store hoặc filesystem. |
| Repository đang `Read-only` trong thời gian đóng băng hoặc di chuyển | Xác nhận lịch thay đổi và người sở hữu. Chỉ mở quyền ghi sau khi trạng thái đóng băng được gỡ bỏ theo quy trình. |
| Môi trường thử nghiệm cần thay thế artifact liên tục | Cân nhắc `Allow redeploy` trên hosted repository riêng cho thử nghiệm, giới hạn người dùng và không tái sử dụng repository này cho release production. |

Với release production, cách an toàn là giữ nguyên version đã công bố và phát hành version mới khi nội dung cần sửa. Không bật `Allow redeploy` trên repository release chỉ để làm cho pipeline xanh trở lại. Nếu tổ chức buộc phải thay thế một release đã phát hành do sự cố nghiêm trọng, cần có phê duyệt, ghi nhận checksum cũ và mới, đánh giá ảnh hưởng tới client cache và thông báo cho các nhóm tiêu thụ artifact.

## 5. Kiểm tra các lỗi thường bị nhầm với policy

Không phải mọi lỗi deploy đều do Version Policy hoặc Deployment Policy. Hãy đọc cả HTTP status và nội dung response:

| Dấu hiệu | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| `Repository version policy: RELEASE ... SNAPSHOT` | Version snapshot đang đi vào repository release. | Kiểm tra `project.version`, `snapshotRepository` và endpoint thực tế. |
| `Repository version policy: SNAPSHOT ... version` | Version release đang đi vào repository snapshot. | Kiểm tra `project.version`, `<repository>` và endpoint thực tế. |
| `Repository does not allow updating assets` hoặc redeploy bị cấm | Component hoặc asset đã tồn tại và repository không cho ghi lại. | Tìm component, kiểm tra checksum và Deployment Policy. Phát hành version mới nếu nội dung thay đổi. |
| Repository ở trạng thái `Read-only` | Repository đang khóa ghi. | Xác nhận đây có phải trạng thái bảo trì hoặc chính sách bảo vệ hay không trước khi thay đổi. |
| HTTP `401 Unauthorized` | Thiếu hoặc sai thông tin xác thực. | Kiểm tra `id` của `<server>` trong `settings.xml` có khớp `id` của `<repository>`/`<snapshotRepository>` trong effective POM không; xác minh secret của CI. |
| HTTP `403 Forbidden` | Tài khoản đã xác thực nhưng có thể thiếu quyền deploy hoặc bị giới hạn bởi chính sách truy cập. | Kiểm tra role/privilege trên đúng hosted repository và quyền của service account. |
| HTTP `404 Not Found` | URL, tên repository, đường dẫn hoặc route không đúng; repository có thể không được publish/online. | Xác minh endpoint trong effective POM, trạng thái repository và reverse proxy nếu có. |
| Lỗi Maven layout hoặc POM/path không khớp | `groupId`, `artifactId`, `version` trong POM không tương ứng đường dẫn Maven hoặc cấu trúc asset. | Kiểm tra tọa độ, classifier, packaging và cấu hình layout. Đây là lỗi layout, không phải lý do để bật redeploy. |

Nếu log chỉ ghi `400 Bad Request`, hãy xem phần response body và request log của Nexus để biết rule nào từ chối. Tránh suy luận chỉ từ mã HTTP vì cả version mismatch và redeploy denial đều có thể trả HTTP 400.

## 6. Trường hợp npm và Docker

Version Policy `Release`, `Snapshot`, `Mixed` là khái niệm của Maven repository. Với npm và Docker, cần kiểm tra version hoặc tag của định dạng cùng Deployment Policy của hosted repository.

**npm:** version package nằm trong `package.json`, ví dụ `"name": "@acme/payment-client"` và `"version": "2.4.0"`. Khi một version đã được publish và hosted repository chặn redeploy, hãy kiểm tra tên package, version và repository nhận publish. Nếu nội dung thay đổi, phát hành version SemVer mới. URL group có thể dùng để resolve package; xác nhận endpoint publish và Writable Repository nếu client publish qua group.

**Docker:** tag như `2.4.0` hoặc `latest` gắn với manifest của image. Docker hosted repository hỗ trợ các lựa chọn Deployment Policy thông thường. Khi policy là `Disable redeploy`, Nexus có tùy chọn bổ sung **Allow redeploy only on 'latest' tag** để cho phép cập nhật tag `latest` trong khi các tag khác vẫn bị bảo vệ. Tag `latest` có thể trỏ tới nội dung khác sau mỗi lần push, vì vậy pipeline production nên ghi nhận digest và triển khai theo digest khi cần tái lập chính xác image.

## 7. Quy trình vận hành và phòng ngừa trong CI/CD

Thiết lập pipeline phát hành theo các bước sau:

1. **Tạo version duy nhất cho release.** Dùng tag phát hành hoặc quy tắc version của tổ chức; một version release chỉ đại diện cho một bộ nội dung đã kiểm thử.
2. **Tách luồng snapshot và release.** Build phát triển dùng hậu tố `-SNAPSHOT` và endpoint snapshot. Job release dùng version ổn định và endpoint release.
3. **Kiểm tra effective POM trước deploy.** Ghi version, repository ID và URL đích vào log công khai của job; không ghi thông tin xác thực.
4. **Dùng tài khoản theo mục đích.** Tài khoản deploy chỉ có quyền ghi vào hosted repository tương ứng. Tài khoản dùng để resolve dependency chỉ cần quyền đọc group hoặc proxy cần thiết.
5. **Phát hiện version đã tồn tại.** Pipeline có thể kiểm tra trước khi publish để đưa ra thông báo rõ ràng. Kiểm tra trước chỉ hỗ trợ trải nghiệm; Deployment Policy của Nexus vẫn là hàng rào cuối cùng vì hai job đồng thời có thể cùng kiểm tra rồi cùng deploy.
6. **Xử lý retry có nhận thức trạng thái.** Nếu job mất kết nối sau khi gửi artifact, kiểm tra component và checksum trước khi chạy lại. Không tự động đổi sang `Allow redeploy` hoặc xóa artifact để retry.
7. **Xác minh sau deploy.** Tìm component bằng tọa độ, kiểm tra đủ POM/JAR và classifier cần thiết, so sánh checksum, rồi thử resolve từ group mà consumer sử dụng.
8. **Lưu bằng chứng phát hành.** Ghi version, commit, build ID, repository đích, checksum, thời điểm và người/role thực hiện để có thể truy vết khi phát sinh tranh chấp nội dung.

Sơ đồ quyết định dưới đây giúp phân loại lỗi trước khi thay đổi cấu hình:

```mermaid
flowchart TD
    A[Deploy bị từ chối] --> B{Đọc response body}
    B -->|Version policy mismatch| C[Đối chiếu project.version và Maven Version Policy]
    C --> D[Sửa version hoặc endpoint release/snapshot]
    B -->|Redeploy bị cấm| E[Tìm component và kiểm tra checksum]
    E --> F{Nội dung đã tồn tại có đúng và đầy đủ?}
    F -->|Có| G[Giữ nguyên version; xử lý retry theo trạng thái]
    F -->|Không| H[Phát hành version mới hoặc cleanup có kiểm soát]
    B -->|401 / 403| I[Kiểm tra credentials và privileges]
    B -->|404 hoặc lỗi khác| J[Kiểm tra URL, repository status và layout]
```

## 8. Checklist xử lý một lần deploy thất bại

- [ ] Đã lưu HTTP status, response body, thời điểm và build ID của lần deploy lỗi.
- [ ] Đã xác định `groupId`, `artifactId`, version, packaging và classifier thực tế.
- [ ] Đã đọc effective POM với đúng tham số và profile của job CI.
- [ ] URL đích là hosted repository phù hợp; group URL chỉ dùng theo đúng mục đích publish được hỗ trợ.
- [ ] Maven Version Policy khớp loại version `Release` hoặc `Snapshot`.
- [ ] Deployment Policy là lựa chọn có chủ đích; release production không bị mở redeploy chỉ để bỏ qua lỗi.
- [ ] Đã tìm component hiện có và so sánh danh sách asset, checksum, build ID nếu có.
- [ ] Đã xác minh credentials, server ID và privileges nếu response cho thấy lỗi xác thực hoặc phân quyền.
- [ ] Đã xác minh lại bằng một lần deploy/resolve có kiểm soát và ghi nhận kết quả.

Một release bị từ chối ghi đè thường là tín hiệu Nexus đang bảo vệ tính bất biến của artifact. Khi người vận hành phân biệt đúng Version Policy với Deployment Policy, xác định đúng tọa độ và endpoint, họ có thể sửa luồng phát hành mà vẫn giữ được lịch sử artifact nhất quán cho các pipeline và nhóm sử dụng.

## Tài liệu tham khảo

- [Sonatype: Maven Repositories](https://help.sonatype.com/en/maven-repositories.html) — Version Policy, hosted Maven repositories, group và cấu hình `distributionManagement`.
- [Sonatype: Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — các giá trị Deployment Policy và hành vi của hosted repository.
- [Sonatype: Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html) — khuyến nghị tách Maven group theo loại policy Release và Snapshot.
- [Sonatype: Hosted Repository for Docker](https://help.sonatype.com/en/hosted-repository-for-docker.html) — Deployment Policy và ngoại lệ cho tag `latest`.
- [Sonatype: Repository Management](https://help.sonatype.com/en/repository-management.html) — quản lý repository, trạng thái và quyền quản trị.
- [Sonatype: 2025 Release Notes](https://help.sonatype.com/en/nexus-repository-2025-release-notes.html) — thay đổi thông báo lỗi khi redeploy bị từ chối trong các phiên bản mới.
