# Phân tích deployment ở trạng thái FAILED và tránh đoán lỗi từ một thông báo ngắn

Một deployment trên Central Publisher Portal có thể thất bại ở nhiều giai đoạn: tạo bundle, upload, validation, hoặc đồng bộ artifact lên Maven Central. Một dòng log như `BUILD FAILURE` hay trạng thái `FAILED` chỉ cho biết quy trình chưa hoàn tất; nó chưa nói được nguyên nhân gốc. Nếu sửa theo phỏng đoán, nhóm có thể thay nhầm GAV, tạo nhiều deployment trùng, bỏ mất bằng chứng cần cho hỗ trợ hoặc phát hành một bản khác vẫn chứa cùng lỗi.

Trong chương **Chẩn đoán lỗi** của module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, bài học này hướng dẫn phân tích deployment ở trạng thái FAILED và tránh kết luận từ một thông báo ngắn. Người học sẽ đọc trạng thái và trường errors từ Publisher API, đối chiếu Validation Results với POM và bundle, phân biệt lỗi upload/validation/publishing/consumer resolution, xử lý credential, chữ ký, checksum, namespace và dependency, đồng thời chuẩn bị bằng chứng để tái hiện hoặc gửi Sonatype Support. Mục tiêu là xác định lỗi bằng dữ liệu có thể kiểm tra và chọn bước khắc phục tương ứng.

## 1. Đừng bắt đầu bằng cách đoán nguyên nhân

Khi pipeline báo lỗi, hãy phân biệt ít nhất năm giai đoạn:

| Giai đoạn | Điều đang diễn ra | Bằng chứng chính |
| --- | --- | --- |
| Build/package | Maven hoặc Gradle tạo POM, JAR, sources, Javadoc, signatures và checksums | Build log, effective POM, danh sách file đầu ra |
| Upload | Bundle được gửi tới Central Publisher Portal | HTTP response, deployment ID, log upload |
| Validation | Portal kiểm tra cấu trúc bundle và yêu cầu publish | Deployment state, trường errors, Validation Results |
| Publishing/sync | Deployment đã được chấp nhận và Portal đồng bộ component lên Central | Trạng thái PUBLISHING/PUBLISHED, Central status |
| Consumer resolution | Maven/Gradle hoặc người dùng tải artifact đã công bố | URL repository, HTTP status, dependency tree, cache/log client |

Một số tình huống thường bị hiểu nhầm:

- Upload trả HTTP 201 và có deployment ID chỉ xác nhận Portal đã nhận bundle và tạo deployment. Nó không chứng minh validation thành công.
- Deployment ở VALIDATED đã vượt qua validation nhưng với USER_MANAGED vẫn đang chờ publisher quyết định publish.
- Deployment ở PUBLISHING đang được đồng bộ lên Maven Central; chưa thể kết luận đã hoàn tất.
- Maven plugin kết thúc BUILD SUCCESS sau khi chờ đến validated không có nghĩa release đã ở PUBLISHED.
- Artifact đã PUBLISHED nhưng chưa xuất hiện ngay trong Search hoặc chưa resolve được từ một mirror có thể là vấn đề đồng bộ/index/cache, không nhất thiết là lỗi validation.

Hãy ghi lại giai đoạn đầu tiên có bằng chứng thất bại. Không thay đổi nhiều thứ cùng lúc vì khi deployment tiếp theo thành công, nhóm sẽ không biết thay đổi nào thực sự khắc phục nguyên nhân.

## 2. Vòng đời deployment và ý nghĩa của FAILED

Publisher API trả trạng thái trong trường deploymentState:

| Trạng thái | Ý nghĩa | Hành động chẩn đoán |
| --- | --- | --- |
| PENDING | Upload đã tạo deployment, chờ validation service xử lý | Chờ và kiểm tra lại; chưa kết luận lỗi |
| VALIDATING | Portal đang kiểm tra bundle | Theo dõi tiếp; không upload lặp chỉ vì chưa có kết quả |
| VALIDATED | Bundle vượt qua validation | Đối chiếu GAV/PURL, sau đó publish nếu dùng USER_MANAGED và đã được phê duyệt |
| PUBLISHING | Portal đã bắt đầu đồng bộ lên Maven Central | Chờ trạng thái cuối; không gửi lại publish chỉ vì request trước timeout |
| PUBLISHED | Component đã được đưa lên Maven Central | Kiểm tra artifact từ repository và consumer resolution |
| FAILED | Validation hoặc publishing gặp lỗi; response có thể có trường errors | Đọc toàn bộ lỗi và xác định giai đoạn trước khi sửa |

Điểm quan trọng: FAILED là trạng thái tổng quát. API mô tả trường errors chứa ngữ cảnh bổ sung; không nên suy luận mọi FAILED đều là lỗi POM hoặc chữ ký. Deployment có thể thất bại khi validation hoặc trong quá trình publishing. Đối chiếu trạng thái trong Portal, thông tin errors và log build để xác định đúng giai đoạn.

Nếu state là VALIDATED hoặc FAILED, API cho phép drop deployment. Tuy nhiên, nếu cần Sonatype Support điều tra FAILED, hãy giữ deployment vì các file đi kèm có thể hữu ích cho việc hỗ trợ. Không biến DELETE thành bước dọn tự động mặc định của pipeline.

## 3. Thu thập bằng chứng trước khi sửa

Tạo một hồ sơ sự cố cho mỗi deployment. Tối thiểu cần có:

- Deployment ID và deployment name.
- Thời điểm upload, thời điểm state chuyển sang FAILED và múi giờ.
- Namespace, groupId, artifactId, version và PURL được Portal trả về.
- Publishing type: USER_MANAGED hay AUTOMATIC.
- Toàn bộ response status đã loại bỏ dữ liệu nhạy cảm, đặc biệt trường errors.
- Validation Results trong Portal; ghi lại từng mục failed/warning và nội dung chi tiết.
- Log build của đúng commit/tag, Maven/Gradle Wrapper version và JDK version.
- Danh sách file trong bundle, kích thước, classifier và SHA-256 nội bộ nếu có.
- POM đã sinh, file signature .asc và checksum sidecar tương ứng.
- HTTP status, endpoint, thời gian và request/correlation ID nếu được trả về.
- Các thay đổi gần nhất trong POM, plugin, key, credential, repository hoặc workflow.

Không chỉ chụp dòng cuối cùng của CI. Hãy lưu đoạn log bắt đầu từ bước tạo artifact tới lúc upload/validation kết thúc. Không gửi user token, password, private key, passphrase, Authorization header hoặc toàn bộ environment variables vào ticket hay log.

## 4. Đọc trạng thái bằng Central Publisher API

Nếu đã lưu deployment ID, có thể lấy trạng thái bằng POST endpoint:

~~~http
POST https://central.sonatype.com/api/v1/publisher/status?id=<deployment-id>
Authorization: Bearer <base64-token>
~~~

Ví dụ dùng cURL với file cấu hình header được CI secret store cấp an toàn:

~~~bash
BASE_URL="https://central.sonatype.com/api/v1/publisher"
DEPLOYMENT_ID="replace-with-deployment-uuid"

# CENTRAL_CURL_CONFIG là file tạm có quyền đọc giới hạn,
# chứa header Authorization do secret store tạo.
curl --silent --show-error \
  --config "$CENTRAL_CURL_CONFIG" \
  --request POST \
  "$BASE_URL/status?id=$DEPLOYMENT_ID" \
  --output deployment-status.json

jq . deployment-status.json
~~~

Không bật curl verbose hoặc shell tracing khi request có credential. Nếu không dùng file cấu hình, hãy dùng HTTP client/secret integration của CI để truyền header mà không ghi token vào log hoặc command history. Ví dụ trên giả định runner có jq; nếu response không phải JSON, lưu raw body và HTTP status để điều tra trước khi parse.

Response thành công thường có các trường:

- deploymentId: ID cần dùng cho các thao tác tiếp theo.
- deploymentName: tên hiển thị của deployment.
- deploymentState: trạng thái hiện tại.
- purls: Package URLs của component trong deployment.
- errors: ngữ cảnh bổ sung khi deployment gặp lỗi.

Không giả định errors luôn có một schema cố định hoặc chỉ có một phần tử. Lưu nguyên cấu trúc JSON đã nhận, đọc mọi entry và so sánh với Validation Results trên Portal. Nếu trường errors không xuất hiện, kiểm tra Portal UI và log của upload/publishing; đừng tự tạo thông báo lỗi thay cho dữ liệu thực.

Tài liệu: [Portal Publisher API — Verify Status of the Deployment](https://central.sonatype.org/publish/publish-portal-api/).

## 5. Phân biệt lỗi upload với lỗi validation

Hai giai đoạn này thường bị gộp thành một trong báo cáo CI:

| Dấu hiệu | Upload | Validation |
| --- | --- | --- |
| Có deployment ID | Thường có nếu upload đã được Portal chấp nhận | Có |
| Có deployment trong Portal | Có | Có |
| State | PENDING/VALIDATING sau khi nhận upload; có thể chưa tạo deployment nếu request bị từ chối | FAILED nếu kiểm tra bundle không đạt |
| Bằng chứng | HTTP response, lỗi mạng, kích thước/định dạng archive, authentication | errors, Validation Results, nội dung POM và file bundle |
| Cách xử lý | Sửa request, credential, network hoặc archive rồi upload lại | Sửa artifact/bundle trong build, tạo deployment mới |

Nếu upload không tạo deployment ID, trước hết kiểm tra HTTP status và response body. Nếu Portal đã trả deployment ID, lưu ID đó; đừng upload lại cùng bundle chỉ vì bước poll trạng thái chưa hoàn tất.

Central Publisher Portal hỗ trợ upload bundle ZIP theo Maven Repository Layout. Tài liệu hiện nêu archive tối đa 1 GB và khuyến nghị kiểm tra file có giải nén được hay không nếu upload lỗi hoặc không tạo deployment. Nếu archive hợp lệ, dưới giới hạn nhưng vẫn không upload được, lưu bằng chứng và liên hệ Central Support.

## 6. Kiểm tra GAV, namespace và version

Nhiều lỗi có thể bắt nguồn từ tọa độ hoặc quyền publish:

- groupId không thuộc namespace đã xác minh hoặc tài khoản hiện tại không có quyền publish.
- artifactId hoặc version trong POM khác với đường dẫn Maven Repository Layout.
- Một module trong multi-module build dùng sai version hoặc POM parent không thể resolve.
- Release version kết thúc bằng -SNAPSHOT; Central dùng hậu tố này cho version phát triển.
- Bundle chứa nhiều module nhưng có component sai GAV hoặc trùng tọa độ đã công bố.
- Publisher dùng nhầm account/token hoặc namespace không thuộc organization đang thao tác.

Đối chiếu ba nơi:

1. POM thực tế nằm trong bundle.
2. Đường dẫn thư mục trong ZIP theo groupId/artifactId/version.
3. PURL trong response status hoặc Deployment card.

Ví dụ, POM khai báo com.acme.libs:acme-core:4.2.0 thì đường dẫn trong bundle phải phản ánh đúng tọa độ đó. Đừng chỉ nhìn tên ZIP hoặc deployment name; tên hiển thị không thay thế GAV.

Nếu quyền namespace có vấn đề, kiểm tra namespace trong Central Publisher Portal và người dùng được cấp quyền. Lỗi authorization không thể khắc phục bằng cách sửa JAR hoặc tạo lại checksum.

## 7. Kiểm tra POM metadata

Central yêu cầu POM có tọa độ chính xác và thông tin mô tả dự án. Với một thư viện JVM thông thường, rà các trường:

- groupId, artifactId, version và packaging.
- name, description và url.
- licenses.
- developers.
- scm: connection, developerConnection, url và tag nếu có.
- Dependencies đúng để consumer resolve dependency bắc cầu.

Ví dụ POM rút gọn:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.acme.libs</groupId>
    <artifactId>acme-core</artifactId>
    <version>4.2.0</version>
    <packaging>jar</packaging>

    <name>Acme Core</name>
    <description>Core APIs for Acme libraries</description>
    <url>https://github.com/acme/acme-core</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
        </license>
    </licenses>

    <developers>
        <developer>
            <name>Acme Maintainers</name>
            <organization>Acme</organization>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://github.com/acme/acme-core.git</connection>
        <url>https://github.com/acme/acme-core</url>
        <tag>v4.2.0</tag>
    </scm>
</project>
~~~

Đây là ví dụ minh họa; thay bằng thông tin thật của dự án. Không thêm metadata giả chỉ để qua validation. Kiểm tra POM đã được publish/bundle tạo ra, không chỉ kiểm tra source POM vì plugin có thể sinh POM khác sau khi interpolate properties hoặc flatten.

Có thể dùng:

~~~bash
./mvnw help:effective-pom -Dverbose
~~~

Với Gradle maven-publish, kiểm tra POM được sinh trong thư mục build/publications hoặc output publication tương ứng. Nếu module phụ thuộc vào parent POM, xác nhận parent được publish/resolve hoặc POM consumer đã được xử lý theo chiến lược dự án.

## 8. Kiểm tra sources, Javadoc, signatures và checksums

Với component có packaging khác pom, Central yêu cầu sources JAR và Javadoc JAR tương ứng. Các file triển khai cần chữ ký GPG/PGP .asc; checksum .md5 và .sha1 là bắt buộc theo hướng dẫn yêu cầu hiện hành, còn .sha256 và .sha512 được hỗ trợ nhưng không bắt buộc.

Ví dụ với artifact chính:

~~~text
acme-core-4.2.0.jar
acme-core-4.2.0.jar.asc
acme-core-4.2.0.jar.md5
acme-core-4.2.0.jar.sha1

acme-core-4.2.0-sources.jar
acme-core-4.2.0-sources.jar.asc
acme-core-4.2.0-sources.jar.md5
acme-core-4.2.0-sources.jar.sha1

acme-core-4.2.0-javadoc.jar
acme-core-4.2.0-javadoc.jar.asc
acme-core-4.2.0-javadoc.jar.md5
acme-core-4.2.0-javadoc.jar.sha1

acme-core-4.2.0.pom
acme-core-4.2.0.pom.asc
acme-core-4.2.0.pom.md5
acme-core-4.2.0.pom.sha1
~~~

Lưu ý:

- Mỗi file được publish cần signature .asc tương ứng, ngoại trừ file checksum.
- Checksum file không cần signature.
- File .asc không cần checksum sidecar.
- Tên file, version và classifier phải khớp chính xác.
- Sources/Javadoc của đúng module và version cần được tạo trong build đó.
- Nếu ký lỗi, kiểm tra key được chọn, keyring, passphrase/secret injection và log signing task; không đưa private key vào repo.

Lệnh GPG có thể dùng để xác minh signature đã tạo:

~~~bash
gpg --verify acme-core-4.2.0.jar.asc acme-core-4.2.0.jar
gpg --verify acme-core-4.2.0.pom.asc acme-core-4.2.0.pom
~~~

Xác minh signature local chỉ kiểm tra chữ ký khớp file và khóa được dùng; vẫn phải đối chiếu fingerprint của public key theo quy trình tin cậy của tổ chức.

## 9. Lỗi thường gặp trong Maven build và plugin

| Triệu chứng | Điều tra | Hướng khắc phục |
| --- | --- | --- |
| Maven deploy thành công nhưng Portal không có deployment | Kiểm tra plugin thực sự đang dùng và endpoint đích | Maven Deploy Plugin gửi PUT theo Maven layout; nếu dùng OSSRH compatibility service, cần manual upload endpoint |
| Plugin báo không tìm thấy credentials/server ID | Đối chiếu publishingServerId trong plugin với server id trong settings.xml | Dùng cùng ID, cấp Portal user token trong settings.xml/secret store |
| HTTP 401 | Token sai, token cũ, sai username/password hoặc token đã bị thu hồi | Tạo Portal user token mới và cập nhật secret; không in credential vào log |
| HTTP 403 | Kiểm tra quyền publish, namespace, account và trạng thái xác minh namespace | Xác nhận user được cấp quyền cho namespace; liên hệ Support nếu quyền không đúng |
| Bundle tạo được nhưng validation fail | Kiểm tra POM, sources/Javadoc, signatures, checksums và đường dẫn archive | Sửa cấu hình/build output rồi tạo deployment mới |
| Multi-module release bị lỗi do component đã publish | Kiểm tra các module cũ bị đóng gói lại | Chỉ đưa component cần phát hành vào bundle; với central-publishing-maven-plugin, xem ignorePublishedComponents/skipPublishing theo đúng mục đích |
| Build SUCCESS nhưng release chưa PUBLISHED | Xem cấu hình waitUntil và autoPublish | Với autoPublish=false, publish deployment VALIDATED trong Portal; với automatic, tiếp tục poll tới PUBLISHED |
| GPG signing task lỗi trong CI | Kiểm tra secret/keyring, pinentry và cấu hình non-interactive | Cấu hình signing key qua secret management và runner phù hợp; không commit private key |

Đối với central-publishing-maven-plugin, mặc định autoPublish=false và waitUntil=validated. Nếu plugin dừng ở validated, điều đó có nghĩa bundle đã upload và validation đạt; publisher vẫn cần bước publish. Nếu waitUntil=uploaded, plugin chỉ chờ upload, các lỗi validation cần được kiểm tra riêng trong Portal. Chỉ dùng waitUntil=published cùng autoPublish=true khi pipeline được phép tự động công khai release.

## 10. Lỗi thường gặp trong Gradle publication

Với Gradle, phân biệt lỗi build task, lỗi publish PUT và lỗi Portal validation:

~~~bash
./gradlew tasks --all
./gradlew publishToMavenLocal --info
# Example when the publishing repository is named maven
./gradlew publishAllPublicationsToMavenRepository --info
./gradlew dependencies --configuration runtimeClasspath
~~~

Tên task publish thực tế được Gradle tạo từ publication và repository name; xem danh sách task trước khi chạy. publishToMavenLocal giúp kiểm tra POM và artifact publication local, nhưng không chứng minh Central chấp nhận bundle.

Các điểm cần kiểm tra:

- Publication có artifact chính, sources và Javadoc đúng không?
- POM được sinh có đúng GAV, license, developers, SCM và dependencies không?
- Signing plugin có ký đủ artifact/POM được publish không?
- Checksum có được tạo cho đúng file và đúng định dạng không?
- Repository credentials được lấy từ secret store và không rỗng không?
- Publication task có đang gửi tới đúng repository URL không?
- Có artifact classifier trùng tên hoặc output thừa không?

Một số cấu hình Gradle có thể sinh checksum cho chính file .asc, làm tăng số lượng file. Central không yêu cầu checksum cho signature files; nếu build lỗi do checksum của .asc hoặc bundle có quá nhiều file thừa, rà lại plugin checksum và cấu hình publication theo tài liệu Gradle/Sonatype. Không xóa file bắt buộc chỉ để giảm số lượng file.

## 11. Bundle ZIP không hợp lệ hoặc thiếu file

Nếu dùng bundle upload, xác minh ZIP trước khi gửi:

~~~bash
unzip -t central-bundle.zip
unzip -l central-bundle.zip
~~~

Cấu trúc phải theo Maven Repository Layout, ví dụ:

~~~text
com/acme/libs/acme-core/4.2.0/
    acme-core-4.2.0.pom
    acme-core-4.2.0.pom.asc
    acme-core-4.2.0.pom.md5
    acme-core-4.2.0.pom.sha1
    acme-core-4.2.0.jar
    acme-core-4.2.0.jar.asc
    acme-core-4.2.0.jar.md5
    acme-core-4.2.0.jar.sha1
    acme-core-4.2.0-sources.jar
    acme-core-4.2.0-sources.jar.asc
    acme-core-4.2.0-sources.jar.md5
    acme-core-4.2.0-sources.jar.sha1
    acme-core-4.2.0-javadoc.jar
    acme-core-4.2.0-javadoc.jar.asc
    acme-core-4.2.0-javadoc.jar.md5
    acme-core-4.2.0-javadoc.jar.sha1
~~~

Các đường dẫn trên là ví dụ. Không đặt toàn bộ cấu trúc dưới một thư mục gốc tùy ý nếu điều đó làm Maven layout bị lệch. Kiểm tra tên file, GAV, classifier và checksum sau khi giải nén, không chỉ trước khi tạo ZIP.

Nếu upload archive bị lỗi, kiểm tra kích thước. Central Publisher Portal hiện cho phép archive tối đa 1 GB. Nếu ZIP nhỏ hơn giới hạn nhưng không giải nén được, tạo lại archive bằng công cụ chuẩn và kiểm tra CRC trước khi gửi. Nếu archive hợp lệ, dưới giới hạn mà upload vẫn thất bại, giữ log và gửi Central Support.

## 12. Khi deployment FAILED sau validation hoặc khi đang publishing

Đọc state và thời điểm thay đổi:

- Nếu FAILED ngay sau VALIDATING, ưu tiên xem Validation Results và errors; thường cần sửa bundle.
- Nếu deployment đã VALIDATED rồi được publish, sau đó FAILED, xem thông tin publishing/sync và Central status. Không kết luận lỗi POM nếu validation đã thành công.
- Nếu state là PUBLISHING, tiếp tục poll; không gửi lại publish hoặc upload bundle trùng.
- Nếu state là PUBLISHED, chuyển sang kiểm tra URL artifact, POM, checksum và consumer resolution.
- Nếu state không thay đổi bất thường trong thời gian dài, kiểm tra Central Status Page và thời gian request; nếu dịch vụ ổn định nhưng deployment vẫn mắc kẹt, gửi Support deployment ID.

Một HTTP 204 từ lệnh publish chỉ cho biết yêu cầu được chấp nhận. Đọc status lại để biết Portal đã chuyển sang PUBLISHING hay PUBLISHED. Không đánh dấu release hoàn tất chỉ dựa vào response của thao tác publish.

Nếu request timeout, giữ deployment ID và gọi status trước khi retry. Nếu status cho thấy PUBLISHING hoặc PUBLISHED, không gửi lại publish. Nếu status vẫn VALIDATED, xác minh quyết định và mới xem xét thao tác tiếp theo. Không giả định request lặp luôn vô hại.

## 13. Consumer không tìm thấy artifact sau khi PUBLISHED

Khi Portal báo PUBLISHED nhưng Maven/Gradle vẫn báo không resolve được dependency, tách ba câu hỏi:

1. Artifact có tồn tại tại Maven Repository URL theo đúng GAV không?
2. Client có đang truy cập đúng repository và dùng đúng tọa độ không?
3. Central Search/index hoặc mirror/cache đã cập nhật chưa?

Ví dụ URL cho tọa độ com.acme.libs:acme-core:4.2.0:

~~~text
https://repo.maven.apache.org/maven2/com/acme/libs/acme-core/4.2.0/acme-core-4.2.0.pom
https://repo.maven.apache.org/maven2/com/acme/libs/acme-core/4.2.0/acme-core-4.2.0.jar
~~~

Dùng curl để kiểm tra trực tiếp:

~~~bash
curl --head \
  "https://repo.maven.apache.org/maven2/com/acme/libs/acme-core/4.2.0/acme-core-4.2.0.pom"
~~~

Nếu URL trả 404:

- Kiểm tra chính xác groupId/artifactId/version và chữ hoa/thường.
- Xác nhận Portal state thực sự là PUBLISHED, không phải VALIDATED/PUBLISHING.
- Chờ quá trình đồng bộ; kiểm tra lại trực tiếp repository sau một khoảng thời gian.
- Xem có classifier hoặc packaging khác với URL đang thử không.
- Kiểm tra mirror/proxy nội bộ có cache negative result hoặc chưa đồng bộ không.

Nếu URL trả 200 nhưng Maven/Gradle vẫn resolve thất bại, xem settings.xml, repositories, mirrorOf, Gradle repository declarations, proxy, TLS và cache local. Với Maven có thể chạy:

~~~bash
./mvnw -U -X dependency:get \
  -Dartifact=com.acme.libs:acme-core:4.2.0
~~~

Không chia sẻ log -X nguyên trạng nếu có thể chứa URL nội bộ hoặc thông tin xác thực; hãy sanitize trước khi gửi. Với Gradle, dùng dependencyInsight và --info để xem version/repository được chọn.

Central Support nêu rằng nếu release đã công khai nhưng kết quả chưa xuất hiện sau 4 giờ hoặc có sai lệch, publisher có thể gửi yêu cầu hỗ trợ kèm deployment ID và thời điểm phát hành. Search/index và artifact repository là các hệ thống liên quan nhưng không nên coi chúng là cùng một phép kiểm tra.

## 14. Lỗi do version đã tồn tại hoặc bundle đa module

Maven Central áp dụng chính sách bất biến với component đã công khai. Không thể dùng lại cùng GAV để thay JAR/POM sau khi version đã PUBLISHED. Nếu một deployment chứa component đã publish, validation/publishing có thể báo lỗi vì trùng hoặc cố ghi lại component hiện hữu.

Trong dự án multi-module:

- Kiểm tra mỗi module có GAV riêng và module nào thực sự cần phát hành.
- Không đưa lại parent POM hoặc child artifact đã công bố nếu plugin không được cấu hình để loại bỏ component cũ.
- Dùng release version mới cho component cần sửa.
- Cập nhật BOM để trỏ tới tập version mới đã kiểm thử.
- Ghi release notes nêu rõ module nào thay đổi và module nào giữ nguyên.
- Kiểm tra POM của module phụ thuộc đang trỏ tới đúng version đã công bố.

Với central-publishing-maven-plugin, tùy chọn ignorePublishedComponents có thể loại các component đã publish trước đó khỏi bundle trong một số multi-module workflow. Hãy đọc đúng semantics của plugin version đang dùng và xác minh danh sách file bundle sau khi loại trừ; đừng bật tùy chọn chỉ để che một lỗi GAV.

## 15. Khi nào giữ deployment FAILED và khi nào drop?

Không tự động drop mọi deployment FAILED. Dùng nguyên tắc sau:

| Tình huống | Hành động |
| --- | --- |
| Cần Sonatype Support điều tra | Giữ deployment, lưu ID và bằng chứng |
| Validation fail, nhóm tự xác định được lỗi và đã lưu bằng chứng | Giữ trong thời gian cần điều tra; sau đó có thể drop theo chính sách nội bộ |
| Deployment FAILED không cần hỗ trợ, không có giá trị điều tra | Có thể drop nếu state/API cho phép và đúng ID |
| Deployment VALIDATED nhưng nhóm quyết định không phát hành | Drop nếu chắc chắn đúng deployment |
| Deployment PUBLISHING | Chờ trạng thái; không drop theo giả định |
| Deployment PUBLISHED | Không dùng drop để thu hồi component công khai |

Publisher API cho phép DELETE deployment ở VALIDATED hoặc FAILED. Nếu cần hỗ trợ một deployment FAILED, Sonatype khuyến nghị không drop vì các file gắn với deployment có thể cần để điều tra. Drop deployment không xóa artifact đã PUBLISHED và không phải cơ chế rollback Maven Central.

Khi cần phát hành lại sau khi sửa lỗi validation, tạo bundle mới và deployment mới. Nếu component đã PUBLISHED, phát hành version mới theo chính sách version của dự án.

## 16. Chuẩn bị ticket hỗ trợ có thể xử lý được

Trước khi liên hệ Central Support, kiểm tra Central Status Page và tài liệu FAQ liên quan. Sau đó chuẩn bị một gói thông tin ngắn, có thể tái hiện:

- Deployment ID, namespace và GAV/PURL.
- State và timestamp gần nhất.
- Nội dung errors/Validation Results nguyên văn.
- Build tool, plugin version, JDK, OS/runner và publishing type.
- Bước thực hiện trước khi lỗi xảy ra, endpoint và HTTP status.
- Bundle ZIP hoặc danh sách file/size/checksum nếu Support yêu cầu.
- POM đã sinh và log đã sanitize.
- Các lần thử lại, thay đổi đã thực hiện và kết quả từng lần.
- Central Status Page có sự cố liên quan hay không.

Gửi yêu cầu qua [Sonatype Central Support](https://central.sonatype.org/pages/support/). Không gửi user token, password, private key, passphrase, Authorization header hoặc credential nội bộ. Sonatype nói rõ Support không yêu cầu những bí mật này; nếu gửi nhầm, token có thể bị thu hồi và tài khoản phải khôi phục.

## 17. Quy trình xử lý FAILED theo từng bước

~~~mermaid
flowchart TD
    A["Pipeline hoặc Portal báo lỗi"] --> B["Ghi deployment ID, GAV và timestamp"]
    B --> C["Đọc status và errors"]
    C --> D{"State hiện tại?"}
    D -->|"PENDING / VALIDATING"| E["Chờ và poll lại"]
    D -->|"VALIDATED"| F["Đối chiếu PURL/GAV và quyết định publish/drop"]
    D -->|"PUBLISHING"| G["Kiểm tra Central Status, poll tiếp"]
    D -->|"PUBLISHED"| H["Kiểm tra artifact URL và consumer resolution"]
    D -->|"FAILED"| I["Đọc Validation Results và phân loại lỗi"]
    I --> J{"Có đủ bằng chứng tự khắc phục?"}
    J -->|"Có"| K["Sửa build/bundle và tạo deployment mới"]
    J -->|"Không"| L["Giữ deployment và gửi Central Support"]
    K --> M["Validation lại và kiểm tra trạng thái"]
    M --> N["Chỉ publish khi VALIDATED và được phê duyệt"]
~~~

Thứ tự thao tác nên giữ ổn định:

1. Ghi lại trạng thái ban đầu, ID và lỗi.
2. Xác định lỗi nằm ở build, upload, validation, publishing hay consumer resolution.
3. Thay đổi một nhóm cấu hình liên quan trực tiếp tới bằng chứng.
4. Build lại và kiểm tra bundle local trước khi upload.
5. Tạo deployment mới, theo dõi tới trạng thái cuối.
6. Giữ lại deployment FAILED cũ nếu cần Support hoặc audit.
7. Sau PUBLISHED, tải artifact và kiểm tra consumer resolution.

## 18. Checklist và câu hỏi tự kiểm tra

**Checklist chẩn đoán**

- [ ] Đã ghi deployment ID, namespace, GAV/PURL và timestamp.
- [ ] Đã lấy status bằng Publisher API hoặc Portal UI.
- [ ] Đã đọc toàn bộ errors và Validation Results.
- [ ] Đã xác định lỗi ở build, upload, validation, publishing hay consumer resolution.
- [ ] Đã đối chiếu GAV giữa POM, Maven layout và PURL.
- [ ] Đã kiểm tra sources/Javadoc, signatures và checksums.
- [ ] Đã kiểm tra license, developers, SCM và các POM metadata bắt buộc.
- [ ] Đã kiểm tra token/namespace nếu có lỗi authorization.
- [ ] Đã xác minh ZIP giải nén được, đúng Maven layout và dưới giới hạn kích thước.
- [ ] Đã kiểm tra duplicate GAV/multi-module component.
- [ ] Đã giữ deployment FAILED nếu cần Sonatype Support điều tra.
- [ ] Đã kiểm tra Central Status trước khi kết luận lỗi dịch vụ.
- [ ] Đã xác nhận PUBLISHED và tải thử artifact sau khi phát hành.

**Câu 1.** HTTP 201 sau upload có nghĩa component đã xuất hiện trên Maven Central chưa?

**Đáp án:** Chưa. HTTP 201 cho biết bundle đã được nhận và deployment ID được tạo. Cần theo dõi validation và publishing tới PUBLISHED.

**Câu 2.** Trạng thái FAILED luôn có nghĩa POM sai phải không?

**Đáp án:** Không. FAILED có thể phát sinh trong validation hoặc publishing. Đọc trường errors và Validation Results để xác định giai đoạn và nguyên nhân.

**Câu 3.** Vì sao không nên drop ngay một deployment FAILED?

**Đáp án:** Nếu cần Sonatype Support, các file của deployment có thể cần để điều tra. Giữ deployment, ID và lỗi cho tới khi xác định không cần hỗ trợ.

**Câu 4.** Sources JAR, Javadoc JAR, checksum và signature có vai trò gì?

**Đáp án:** Sources/Javadoc hỗ trợ consumer đọc mã nguồn và tài liệu; checksum giúp kiểm tra tính toàn vẹn; chữ ký GPG/PGP giúp xác minh file được ký bằng khóa publisher. Các file phải khớp tên và version.

**Câu 5.** Vì sao BUILD SUCCESS có thể chưa phải PUBLISHED?

**Đáp án:** Plugin có thể chỉ chờ tới uploaded hoặc validated. Với autoPublish=false, deployment VALIDATED còn chờ publisher bấm Publish. Đọc state thực tế thay vì suy luận từ kết quả build.

**Câu 6.** Nếu Portal báo PUBLISHED nhưng Maven vẫn báo 404, nên làm gì?

**Đáp án:** Kiểm tra URL trực tiếp theo GAV, xác nhận state, classifier và repository/mirror. Chờ đồng bộ nếu cần; nếu sau thời gian hỗ trợ quy định vẫn thiếu hoặc sai lệch, gửi Support deployment ID và thời điểm phát hành.

**Câu 7.** Có thể sửa JAR đã PUBLISHED bằng cách upload lại cùng GAV không?

**Đáp án:** Không. Component công khai là bất biến. Phát hành version mới có bản sửa và cập nhật hướng dẫn nâng cấp.

---

## Tài liệu tham khảo chính thức

- [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/)
- [Sonatype — Central Publisher Portal Guide and Component Validation](https://central.sonatype.org/publish/publish-portal-guide/)
- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/)
- [Sonatype — Maven Central Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/)
- [Sonatype — Uploading a Deployment Bundle](https://central.sonatype.org/publish/publish-portal-upload/)
- [Sonatype — Support and Troubleshooting](https://central.sonatype.org/pages/support/)
- [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/)
- [Sonatype — What Happened to My Deployments?](https://central.sonatype.org/faq/what-happened-to-my-deployments/)
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)

Tài liệu, endpoint, plugin option và yêu cầu của Sonatype có thể thay đổi theo thời gian. Hãy kiểm tra tài liệu Portal hiện hành và phiên bản plugin thực tế trước khi sửa pipeline. Các GAV, URL, deployment ID và tên file trong ví dụ chỉ mang tính minh họa.

**Nguyên tắc áp dụng:** Một thông báo ngắn chỉ là dấu hiệu bắt đầu điều tra. Hãy lấy deployment ID, đọc state và errors, đối chiếu Validation Results với đúng bundle/POM, rồi mới chọn cách sửa. Giữ deployment FAILED khi cần hỗ trợ; chỉ đánh dấu phát hành hoàn tất khi trạng thái là PUBLISHED và consumer có thể resolve đúng artifact.

