# Đồng nhất VALIDATED với PUBLISHED

## 1. Vì sao đây là một sai lầm nguy hiểm?

Trong Central Publisher Portal, trạng thái VALIDATED có nghĩa bundle đã vượt qua các bước validation. Trạng thái đó chưa có nghĩa artifact đã được công bố trên Maven Central. Với deployment kiểu USER_MANAGED, sau khi validation thành công, deployment vẫn chờ publisher chủ động bấm Publish trong Portal hoặc gọi Publisher API. Sau thao tác đó, deployment chuyển sang PUBLISHING và chỉ hoàn tất khi đạt PUBLISHED.

Sai lầm thường xuất hiện trong CI/CD: pipeline chạy mvn deploy, plugin in BUILD SUCCESS, nhóm phát hành tưởng rằng version đã có thể được consumer tải. Nhưng cấu hình Maven plugin mặc định chờ tới VALIDATED. Build có thể kết thúc thành công trong khi deployment vẫn chờ Publish thủ công.

Hậu quả có thể là:

- Release note thông báo version mới trước khi artifact có mặt trên Maven Central.
- Downstream build nhận 404 khi resolve GAV vừa được công bố nội bộ.
- Pipeline đánh dấu release thành công dù deployment chưa qua bước publish.
- Các job phụ thuộc vào version mới chạy quá sớm và thất bại.
- Người trực vận hành upload lại bundle, tạo deployment trùng hoặc khó theo dõi.

Trong module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, cần phân biệt rõ validation, publish và consumer verification để tránh báo trạng thái release sai.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích chính xác ý nghĩa của VALIDATED, PUBLISHING và PUBLISHED.
2. Phân biệt publishingType USER_MANAGED và AUTOMATIC.
3. Đọc log Maven plugin để nhận ra BUILD SUCCESS chỉ xác nhận validation.
4. Truy vấn deployment state bằng Publisher API hoặc Portal UI.
5. Cấu hình Maven plugin để chờ tới PUBLISHED khi automatic publishing được bật.
6. Xây dựng release gate không đánh dấu thành công trước khi Portal xác nhận publish.
7. Kiểm tra artifact từ góc nhìn consumer sau khi PUBLISHED.

## 2. Vòng đời deployment trên Central Publisher Portal

Một deployment trải qua các trạng thái riêng. Không coi các trạng thái trung gian là tương đương:

| State | Ý nghĩa | Có thể xem là đã publish lên Maven Central? |
| --- | --- | --- |
| PENDING | Bundle đã được upload và đang chờ validation service xử lý | Không |
| VALIDATING | Portal đang chạy các bước validation | Không |
| VALIDATED | Validation đạt; với USER_MANAGED, deployment chờ publisher bấm Publish | Không |
| PUBLISHING | Đã được publish thủ công hoặc tự động; Portal đang đồng bộ artifact lên Maven Central | Chưa |
| PUBLISHED | Artifact đã được upload thành công lên Maven Central | Có |
| FAILED | Validation hoặc publish gặp lỗi; response có thể kèm errors | Không |

Hai điểm cần nhớ:

- VALIDATED xác nhận bundle đáp ứng yêu cầu validation của Portal.
- PUBLISHED xác nhận quá trình publish lên Maven Central đã hoàn tất theo trạng thái deployment.

Luồng thường gặp:

~~~mermaid
flowchart TD
    A["Upload bundle"] --> B["PENDING"]
    B --> C["VALIDATING"]
    C --> D{"Validation passed?"}
    D -->|No| X["FAILED"]
    D -->|Yes: USER_MANAGED| E["VALIDATED"]
    E --> F["Publisher clicks Publish"]
    F --> G["PUBLISHING"]
    D -->|Yes: AUTOMATIC| G
    G --> H{"Publishing completed?"}
    H -->|No / error| X
    H -->|Yes| I["PUBLISHED"]
~~~

Luồng AUTOMATIC tự chuyển sang publish sau khi validation đạt. Luồng USER_MANAGED dừng ở VALIDATED cho tới khi người có quyền thực hiện Publish. Publisher API mô tả rõ các state này và cách chuyển từ VALIDATED sang PUBLISHING. https://central.sonatype.org/publish/publish-portal-api/

## 3. VALIDATED xác nhận điều gì?

Portal validation kiểm tra deployment bundle theo các yêu cầu phát hành Maven Central. Tùy loại artifact, các kiểm tra có thể bao gồm:

- POM có tọa độ và metadata cần thiết.
- Namespace và component phù hợp với quy tắc publishing.
- Cấu trúc Maven Repository Layout hợp lệ.
- Artifact có checksum và chữ ký theo yêu cầu.
- Các file bắt buộc như sources/Javadoc có mặt.
- Version và các thông tin phát hành đáp ứng policy.

Nếu validation thất bại, deployment chuyển sang FAILED và Portal hiển thị Validation Results cùng thông tin lỗi.

Nếu validation thành công, Portal xác nhận bundle đủ điều kiện để publish. Validation không phải thao tác đồng bộ artifact lên repository công khai. Với USER_MANAGED, publisher vẫn phải chọn Publish; với AUTOMATIC, hệ thống bắt đầu bước publish tự động.

Vì vậy, VALIDATED là một cổng kiểm tra chất lượng đầu vào của release. Nó không phải bằng chứng consumer đã có thể resolve GAV từ Maven Central.

## 4. Upload thành công cũng chưa có nghĩa publish thành công

Publisher API nhận bundle qua endpoint:

~~~text
POST https://central.sonatype.com/api/v1/publisher/upload
~~~

Khi upload được chấp nhận, API trả HTTP 201 và một deployment ID. ID này dùng để truy vấn trạng thái và thực hiện thao tác publish/drop phù hợp.

Ví dụ phản hồi:

~~~text
HTTP/2 201
28570f16-da32-4c14-bd2e-c1acc0782365
~~~

HTTP 201 ở đây chỉ xác nhận deployment đã được tạo từ bundle upload. Nó chưa xác nhận validation hoàn tất và càng chưa chứng minh artifact đã PUBLISHED.

Hãy lưu deployment ID ngay sau upload. Dùng đúng ID đó để truy vấn state đến khi deployment đạt trạng thái cuối hoặc FAILED. Không dùng deployment name giống nhau để suy ra hai lần upload là cùng một deployment.

## 5. Phân biệt USER_MANAGED và AUTOMATIC

Publisher API hỗ trợ hai publishing type:

| publishingType | Hành vi sau upload | Ai kích hoạt publish? |
| --- | --- | --- |
| USER_MANAGED | Chạy validation; khi VALIDATED thì chờ người dùng | Publisher qua Portal UI hoặc Publisher API |
| AUTOMATIC | Chạy validation; nếu đạt thì tự động chuyển sang publish | Central Publisher Portal |

USER_MANAGED là mặc định nếu không chỉ định publishingType. Chế độ này phù hợp khi cần người duyệt release sau validation, ví dụ kiểm tra PURL, release manifest hoặc phê duyệt theo change management.

AUTOMATIC phù hợp với pipeline phát hành đã có đủ approval và gate nội bộ trước khi upload. Dù dùng chế độ nào, pipeline vẫn phải kiểm tra deployment state thực tế; không suy ra PUBLISHED chỉ từ lựa chọn publishingType.

## 6. Quy trình USER_MANAGED: VALIDATED rồi mới Publish

Với quy trình có người phê duyệt:

1. Build artifact và tạo deployment bundle.
2. Upload bundle với publishingType USER_MANAGED.
3. Lưu deployment ID.
4. Chờ Portal validation hoàn tất.
5. Khi state là VALIDATED, đọc Validation Results và xác nhận GAV/PURL.
6. Người có quyền kiểm tra release evidence và bấm Publish.
7. Theo dõi deployment chuyển sang PUBLISHING.
8. Chờ state PUBLISHED.
9. Chạy consumer verification từ Maven Central.
10. Chỉ sau khi các gate bắt buộc đạt mới đánh dấu release pipeline thành công.

Trong Portal UI, publisher mở tab Deployments, chọn đúng deployment ID/name, xem trạng thái và nhấn Publish. Nút Publish chỉ xuất hiện khi deployment đã validation thành công và sẵn sàng được phát hành.

### Publish bằng Publisher API

Với deployment USER_MANAGED đã ở VALIDATED, có thể gửi POST tới endpoint:

~~~text
POST https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>
~~~

Ví dụ:

~~~bash
curl --request POST \
  --header "Authorization: Bearer ${CENTRAL_TOKEN}" \
  "https://central.sonatype.com/api/v1/publisher/deployment/${DEPLOYMENT_ID}"
~~~

Token phải được lấy từ secret store hoặc biến môi trường bảo vệ. Không ghi token thật vào script đã commit, shell history hoặc log CI.

API chấp nhận thao tác publish và deployment chuyển sang PUBLISHING. HTTP 204 từ lệnh này chỉ cho biết yêu cầu publish đã được chấp nhận; vẫn cần truy vấn status cho tới PUBLISHED.

## 7. Quy trình AUTOMATIC: validation tự động chuyển sang publish

Với publishingType AUTOMATIC, hoặc cấu hình Maven plugin autoPublish=true:

1. Upload bundle.
2. Portal chạy validation.
3. Nếu validation đạt, Portal tự khởi động publish.
4. Deployment chuyển sang PUBLISHING.
5. Portal đồng bộ artifact lên Maven Central.
6. Deployment đạt PUBLISHED hoặc FAILED.

Không có bước bấm Publish thủ công trong luồng này. Tuy vậy, job CI cần theo dõi trạng thái đến PUBLISHED nếu yêu cầu của release contract là xác nhận công bố hoàn tất.

Nếu job kết thúc ở VALIDATED vì chỉ chờ validation, automatic publishing có thể vẫn đang chạy ở phía Portal. Đây là một lý do khác khiến BUILD SUCCESS chưa đủ để kết luận release đã xong.

## 8. Sai lầm phổ biến với Maven central-publishing-maven-plugin

Theo tài liệu Sonatype, cấu hình mặc định của plugin:

- autoPublish mặc định là false.
- waitUntil mặc định là validated.

Vì vậy, lệnh mvn deploy có thể upload bundle, chờ validation, in thông báo deployment đã VALIDATED rồi kết thúc với BUILD SUCCESS. Log mẫu của Sonatype còn hướng người dùng truy cập Deployments để hoàn tất publishing thủ công.

Ví dụ cấu hình manual:

~~~xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>0.12.0</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
        <autoPublish>false</autoPublish>
        <waitUntil>validated</waitUntil>
    </configuration>
</plugin>
~~~

Với cấu hình này, BUILD SUCCESS có nghĩa plugin đã đạt trạng thái chờ đã cấu hình là VALIDATED. Publisher vẫn phải thực hiện Publish.

### Cấu hình automatic và đợi tới PUBLISHED

Nếu CI được phép tự động phát hành, cấu hình:

~~~xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>0.12.0</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
        <autoPublish>true</autoPublish>
        <waitUntil>published</waitUntil>
    </configuration>
</plugin>
~~~

Hai tùy chọn có vai trò khác nhau:

- autoPublish=true yêu cầu Portal tự publish sau khi validation đạt.
- waitUntil=published yêu cầu Maven plugin tiếp tục chờ tới khi deployment được công bố thành công.

waitUntil=published yêu cầu bật automatic publishing. Không dùng cấu hình này như một cách chờ thay cho bước approval của USER_MANAGED. Nếu cần manual approval, giữ luồng USER_MANAGED và thực hiện Publish ở bước riêng.

## 9. Hiểu đúng các giá trị waitUntil

Maven plugin hỗ trợ các giá trị:

| waitUntil | Plugin đợi đến khi | Những lỗi được phản ánh trong kết quả lệnh |
| --- | --- | --- |
| uploaded | Bundle đã upload lên Portal | Lỗi upload; validation phải được kiểm tra riêng |
| validated | Bundle đã upload và validation đạt | Lỗi upload và validation |
| published | Bundle đã upload, validation đạt và publish hoàn tất | Lỗi upload, validation và publish |

Giá trị mặc định là validated. Vì thế, việc chỉ thấy lệnh Maven đợi xong không cho biết state cuối của Portal nếu cấu hình không được đọc cùng log.

Một số cấu hình kết hợp:

| autoPublish | waitUntil | Kết quả cần hiểu |
| --- | --- | --- |
| false | validated | Dừng sau validation; chờ manual Publish |
| true | validated | Tự khởi động publish sau validation, nhưng lệnh Maven có thể kết thúc trước khi publish xong |
| true | published | Chờ đến khi Portal xác nhận PUBLISHED |
| false | published | Không hợp lệ cho mục tiêu này vì published wait yêu cầu automatic publishing |

Plugin hiện hành cũng có giới hạn chờ tối đa và chu kỳ polling. Nếu thời gian chờ hết trước khi Portal đạt state yêu cầu, job có thể fail/timeout dù deployment vẫn đang xử lý. Khi đó hãy dùng deployment ID để tiếp tục truy vấn; không upload lại chỉ vì runner ngừng chờ.

Tài liệu cấu hình plugin: https://central.sonatype.org/publish/publish-portal-maven/

## 10. Đọc log để nhận ra BUILD SUCCESS giả định

Ví dụ log theo cấu hình mặc định:

~~~text
[INFO] Uploaded bundle successfully, deployment name: Deployment,
       deploymentId: 9590fb21-a026-4451-9722-a7216b258f4d.
       Deployment will require manual publishing
[INFO] Waiting until Deployment 9590fb21-a026-4451-9722-a7216b258f4d is validated
[INFO] Deployment 9590fb21-a026-4451-9722-a7216b258f4d has been validated.
       To finish publishing visit https://central.sonatype.com/publishing/deployments
[INFO] BUILD SUCCESS
~~~

Đọc theo thứ tự:

1. Bundle upload thành công và Portal cấp deployment ID.
2. Plugin chờ VALIDATED.
3. Portal báo validation đạt.
4. Log nói rõ deployment cần manual publishing.
5. BUILD SUCCESS chỉ là kết quả của lifecycle Maven với cấu hình đang dùng.

Nếu log có câu Deployment will require manual publishing hoặc To finish publishing visit..., release chưa được công bố. Cần Publish deployment đó và chờ PUBLISHED.

Không chỉ tìm chuỗi BUILD SUCCESS trong log. Hãy kiểm tra các dòng deployment ID, waitUntil và trạng thái Portal.

## 11. Truy vấn trạng thái bằng Publisher API

Sau upload, dùng deployment ID để truy vấn:

~~~text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
~~~

Ví dụ:

~~~bash
curl --request POST \
  --header "Authorization: Bearer ${CENTRAL_TOKEN}" \
  "https://central.sonatype.com/api/v1/publisher/status?id=${DEPLOYMENT_ID}"
~~~

Response mẫu:

~~~json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentName": "telemetry-core-1.5.0",
  "deploymentState": "PUBLISHED",
  "purls": [
    "pkg:maven/com.example/telemetry-core@1.5.0"
  ]
}
~~~

Job kiểm tra phải:

- So sánh deploymentId với ID đã nhận từ lần upload hiện tại.
- Xác nhận deploymentName đúng release dự kiến.
- Xác nhận PURL/GAV đúng danh sách component.
- Đọc deploymentState từ response.
- Chỉ chuyển sang gate tiếp theo khi state là PUBLISHED.
- Nếu state FAILED, lưu errors và dừng release.

Ví dụ logic:

~~~text
if deploymentState == PUBLISHED:
    continue_to_consumer_verification()
elif deploymentState == FAILED:
    fail_release_and_archive_errors()
else:
    keep_waiting_with_bounded_polling()
~~~

Không đánh dấu thành công khi state là PENDING, VALIDATING, VALIDATED hoặc PUBLISHING.

## 12. Không dùng webhook làm bằng chứng duy nhất

Central Publisher Portal có webhook để thông báo deployment state. Webhook hữu ích để đánh thức job hoặc gửi thông báo cho nhóm phát hành, nhưng có các hạn chế được Sonatype ghi rõ:

- Thông báo VALIDATED không được gửi khi Maven plugin bật autoPublish.
- Thông báo PUBLISHED có thể bị gửi lặp hoặc có thể không được gửi tùy điều kiện publish.

Do đó:

1. Dùng webhook như tín hiệu báo có thay đổi.
2. Lấy deployment ID từ payload.
3. Truy vấn Publisher API status theo đúng ID.
4. Chỉ cập nhật trạng thái từ kết quả API đã xác nhận.
5. Xử lý webhook trùng theo cách idempotent.
6. Có polling/reconciliation dự phòng nếu webhook bị thiếu.

Một webhook HTTP 200 chỉ chứng minh endpoint nhận webhook đã xử lý request; nó không thay thế việc xác minh deployment state.

## 13. VALIDATED có thể dùng để test trước publish, nhưng không phải public release

Portal hỗ trợ tải nội dung của một deployment đã VALIDATED qua Publisher API để publisher kiểm thử trước khi công bố:

~~~text
/api/v1/publisher/deployment/<deploymentId>/download/<relativePath>
~~~

Điều này hữu ích khi CI tạo release candidate nhưng nhóm muốn kiểm tra local:

- Consumer thử resolve POM/JAR từ deployment cụ thể.
- Kiểm tra BOM, parent POM và dependency graph.
- Chạy compile/test với version sắp phát hành.
- Xác nhận classifier và metadata trước khi bấm Publish.

Artifact được lấy từ deployment download endpoint là nội dung của deployment đang chờ publish. Nó không có nghĩa component đã xuất hiện trên Maven Central public repository.

Sau khi publish, vẫn cần kiểm tra lại bằng repository URL công khai và consumer cache sạch.

## 14. Kiểm tra sau PUBLISHED bằng consumer độc lập

PUBLISHED là xác nhận Portal đã upload deployment thành công lên Maven Central. Để kiểm tra khả năng sử dụng thực tế, chạy một consumer project độc lập.

Ví dụ Maven consumer khai báo:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>telemetry-core</artifactId>
    <version>1.5.0</version>
</dependency>
~~~

Chạy với local repository mới trên Linux/macOS:

~~~bash
VERIFY_REPO="$(mktemp -d)"
mvn -B -U -Dmaven.repo.local="$VERIFY_REPO" clean verify
~~~

Trên Windows PowerShell:

~~~powershell
$verifyRepo = Join-Path $env:TEMP ("m2-central-" + [guid]::NewGuid().ToString("N"))
mvn -B "-Dmaven.repo.local=$verifyRepo" -U clean verify
~~~

Consumer test cần ở project riêng, không dùng cùng Maven Reactor và không chạy mvn install artifact producer trước đó. Nếu không, Maven có thể resolve từ local repository thay vì Central.

Với Gradle, dùng một consumer project khai báo mavenCentral() và dependency GAV đã publish; đặt GRADLE_USER_HOME vào thư mục mới để tránh cache cũ.

Nếu Central Search chưa hiển thị ngay, kiểm tra file POM/JAR qua repository URL trực tiếp và trạng thái API trước. Search indexing và khả năng tải file là hai kiểm tra khác nhau.

## 15. Định nghĩa release success contract cho CI/CD

Đừng dùng một điều kiện duy nhất như lệnh Maven exit code bằng 0. Định nghĩa rõ các gate:

| Gate | Bằng chứng |
| --- | --- |
| Source approved | Protected tag, commit SHA và CI run |
| Build/test | Compile, unit/integration tests và quality checks |
| Bundle ready | GAV, POM, signature, checksum và archive đã được kiểm tra |
| Upload accepted | Deployment ID được Portal trả về |
| Validation passed | API state là VALIDATED hoặc Portal hiển thị validation thành công |
| Publish completed | API state là PUBLISHED |
| Consumer verified | Consumer độc lập resolve và test artifact từ Maven Central |
| Release record | Lưu deployment ID, PURL/GAV, commit, checksum và kết quả |

Trạng thái nội bộ gợi ý:

| Trạng thái | Ý nghĩa |
| --- | --- |
| BUILD_SUCCEEDED | Build/test đạt |
| UPLOADED | Portal đã nhận bundle và trả deployment ID |
| VALIDATED | Portal validation đạt |
| WAITING_FOR_APPROVAL | Chờ người có quyền Publish |
| PUBLISHING | Portal đang đồng bộ release |
| PUBLISHED | Portal xác nhận đã công bố lên Maven Central |
| CONSUMER_VERIFIED | Consumer test đạt |
| RELEASE_SUCCEEDED | Tất cả gate bắt buộc đạt |
| FAILED | Một gate bắt buộc thất bại |

Với USER_MANAGED, pipeline có thể dừng có chủ đích ở WAITING_FOR_APPROVAL và resume sau khi người duyệt Publish. Không gắn trạng thái RELEASE_SUCCEEDED vào job upload/validation.

## 16. Xử lý timeout và retry mà không tạo deployment trùng

Nếu Maven plugin timeout trong khi Portal vẫn PUBLISHING:

1. Lưu deployment ID từ log.
2. Truy vấn Publisher API bằng ID đó.
3. Nếu state còn PUBLISHING, tiếp tục polling với khoảng chờ có giới hạn.
4. Nếu state PUBLISHED, chuyển sang consumer verification.
5. Nếu state FAILED, lưu errors và xử lý nguyên nhân.
6. Chỉ upload deployment mới khi cần sửa bundle hoặc tạo release mới.

Nếu upload request timeout trước khi nhận được deployment ID, kiểm tra Portal Deployments theo deployment name, GAV và thời điểm upload trước khi gửi lại. Không gửi lại upload vô hạn vì có thể tạo nhiều deployment cho cùng release.

Webhook có thể lặp hoặc bị thiếu; vì vậy job resume cần idempotent. Cùng deployment ID và state không được tạo nhiều thao tác Publish hoặc release record trùng lặp.

## 17. Các nhầm lẫn thường gặp và cách sửa

| Nhầm lẫn | Vì sao sai | Cách sửa |
| --- | --- | --- |
| BUILD SUCCESS nghĩa là đã publish | Maven plugin mặc định chờ VALIDATED | Kiểm tra waitUntil và API state |
| HTTP 201 upload nghĩa là public | 201 chỉ trả deployment ID | Poll tới PUBLISHED |
| VALIDATED là PUBLISHED | Validation và publish là hai giai đoạn riêng | Thực hiện Publish hoặc dùng AUTOMATIC |
| PUBLISHING đã hoàn tất | Portal còn đang đồng bộ lên Central | Chờ PUBLISHED |
| autoPublish=true đảm bảo Maven đợi tới cuối | Plugin vẫn mặc định waitUntil=validated | Đặt thêm waitUntil=published |
| waitUntil=published dùng được với manual approval | Giá trị này yêu cầu automatic publishing | Giữ USER_MANAGED và tạo approval/publish job riêng |
| Webhook PUBLISHED là bằng chứng duy nhất | Webhook có thể trùng hoặc thiếu | Xác nhận bằng Publisher API |
| Search chưa thấy artifact nên publish thất bại | Search indexing và repository availability khác nhau | Kiểm tra API state và URL POM/JAR trực tiếp |
| Local consumer resolve thành công nghĩa Central đã có file | Local Maven/Gradle cache có thể chứa artifact | Test với cache sạch từ consumer project độc lập |
| Runner timeout thì upload lại ngay | Deployment trước có thể vẫn đang publish | Resume theo deployment ID |

## 18. Bài tập tự kiểm tra

**Câu 1.** Portal hiển thị VALIDATED. Consumer bất kỳ đã có thể tải artifact từ Maven Central chưa?

*Đáp án:* Chưa thể kết luận. VALIDATED chỉ xác nhận validation đạt; USER_MANAGED còn cần thao tác Publish và chờ PUBLISHED.

**Câu 2.** Maven kết thúc BUILD SUCCESS và log ghi “Deployment has been validated”. Release đã hoàn tất chưa?

*Đáp án:* Chưa. Cần kiểm tra cấu hình waitUntil và trạng thái deployment; log này thường cho biết Maven chỉ chờ tới VALIDATED.

**Câu 3.** USER_MANAGED khác AUTOMATIC ở điểm nào?

*Đáp án:* USER_MANAGED chờ publisher thao tác Publish sau validation; AUTOMATIC tự chuyển sang publish nếu validation đạt.

**Câu 4.** Cấu hình nào giúp Maven plugin đợi tới PUBLISHED?

*Đáp án:* Bật autoPublish=true và đặt waitUntil=published.

**Câu 5.** API publish trả HTTP 204. Có thể đánh dấu PUBLISHED ngay không?

*Đáp án:* Không. HTTP 204 xác nhận yêu cầu publish được chấp nhận; cần truy vấn trạng thái tới PUBLISHED.

**Câu 6.** PUBLISHING có nghĩa gì?

*Đáp án:* Deployment đã được kích hoạt publish và đang được đồng bộ lên Maven Central; chưa phải trạng thái cuối.

**Câu 7.** Webhook không gửi sự kiện PUBLISHED. Có thể deployment vẫn đã publish không?

*Đáp án:* Có. Webhook có thể bị thiếu; truy vấn Publisher API theo deployment ID.

**Câu 8.** Vì sao cần consumer test sau PUBLISHED?

*Đáp án:* Để xác nhận một project độc lập có thể tải POM/JAR và sử dụng dependency từ Maven Central, không dựa vào cache producer.

## 19. Tài liệu tham khảo chính thức

- Sonatype Central — Publisher API (deployment states, manual Publish): https://central.sonatype.org/publish/publish-portal-api/
- Sonatype Central — Maven Plugin (autoPublish, waitUntil, default behavior): https://central.sonatype.org/publish/publish-portal-maven/
- Sonatype Central — Publisher Portal Guide (validation, Publish action, webhooks): https://central.sonatype.org/publish/publish-portal-guide/
- Sonatype Central — Manually Testing a Deployment Bundle: https://central.sonatype.org/publish/publish-portal-api/#manually-testing-a-deployment-bundle
- Sonatype Central — Immutability of Published Components: https://central.sonatype.org/publish/requirements/immutability/
- Sonatype Central — What Happened to My Deployments? (deployment history cleanup): https://central.sonatype.org/faq/what-happened-to-my-deployments/

**Điều cần ghi nhớ:** VALIDATED chỉ có nghĩa validation đã đạt. USER_MANAGED còn phải Publish; AUTOMATIC tự publish sau validation nhưng pipeline vẫn cần đợi state cuối. PUBLISHING chưa phải hoàn tất; PUBLISHED mới xác nhận Portal đã công bố artifact lên Maven Central. Sau đó, consumer test độc lập mới xác nhận release có thể được sử dụng như dự kiến.
