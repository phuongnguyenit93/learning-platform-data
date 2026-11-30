# Chờ trạng thái phù hợp để pipeline không báo thành công quá sớm

Một lệnh `mvn deploy` có thể kết thúc với `BUILD SUCCESS` trong khi artifact vẫn chưa được phát hành công khai trên Maven Central. Với Central Publisher Portal, upload bundle, validation và publish là các giai đoạn riêng. Nếu pipeline chỉ chờ đến lúc bundle được upload hoặc được validation, kết quả thành công của job chỉ xác nhận đến mốc đó.

Để báo cáo đúng trạng thái release, cần chọn `waitUntil` phù hợp với chế độ publish, hiểu ý nghĩa của từng trạng thái deployment và xử lý timeout như một tình huống chưa có kết luận cuối cùng. Bài học thuộc chương **Xuất bản với Maven** của module `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL`, tập trung vào cách phối hợp `autoPublish`, `waitUntil`, thời gian chờ và bước xác minh sau publish.

## 1. Phân biệt thành công của build và thành công của publication

Khi Maven chạy qua Central Publishing Maven Plugin, có nhiều mốc hoàn thành khác nhau:

- Maven build/test/package hoàn tất.
- Plugin đã tạo bundle và upload thành công.
- Central Portal đã kiểm tra bundle và xác nhận hợp lệ.
- Deployment đã được publish.
- Artifact đã có thể được tải từ repository công khai và consumer sử dụng được.

Đây không phải một trạng thái duy nhất. Mỗi mốc trả lời một câu hỏi khác nhau:

| Mốc | Điều đã được xác nhận | Chưa thể kết luận |
| --- | --- | --- |
| Build thành công | Các goal/lifecycle đã chạy không báo lỗi ở mức build. | Bundle đã được upload hay publish. |
| Upload thành công | Portal đã tiếp nhận bundle và trả về deployment ID. | Bundle hợp lệ hoặc được công bố. |
| Validation thành công | Bundle vượt qua các kiểm tra của Portal. | Deployment đã được publish nếu chế độ là manual. |
| Publish thành công | Portal đã đưa deployment lên Maven Central. | Mọi index tìm kiếm/mirror đã cập nhật tức thì hoặc consumer của dự án không có lỗi. |
| Consumer test thành công | Một dự án độc lập tải và sử dụng được artifact trong môi trường đã thử. | Mọi hệ điều hành, JDK và cấu hình đều tương thích. |

Trong pipeline, tên stage và trạng thái báo cáo phải phản ánh đúng mốc đã đạt. Ví dụ, job hoàn thành sau validation nên có kết quả “Validated – waiting for publish approval”, không nên gắn nhãn “Released” hoặc “Published”.

## 2. Vòng đời deployment của Central Portal

Sau khi upload, Portal xử lý deployment theo các trạng thái:

| Trạng thái | Ý nghĩa | Có phải trạng thái cuối? |
| --- | --- | --- |
| `PENDING` | Bundle đã được tiếp nhận và đang chờ validation. | Không. |
| `VALIDATING` | Portal đang kiểm tra bundle. | Không. |
| `VALIDATED` | Bundle vượt qua validation và chờ người dùng publish nếu dùng chế độ manual. | Chưa phải published. |
| `PUBLISHING` | Deployment đã được chấp nhận publish và đang được phân phối lên Maven Central. | Không. |
| `PUBLISHED` | Deployment đã được đưa lên Maven Central thành công. | Có, đối với trạng thái publication của deployment. |
| `FAILED` | Upload, validation hoặc publishing gặp lỗi; Portal cung cấp thông tin lỗi bổ sung. | Có, cần xử lý lỗi. |

Luồng trạng thái thường gặp:

```mermaid
stateDiagram-v2
    [*] --> PENDING: Upload accepted
    PENDING --> VALIDATING
    VALIDATING --> VALIDATED: Validation passed
    VALIDATING --> FAILED: Validation failed
    VALIDATED --> PUBLISHING: Manual Publish / Auto Publish
    PUBLISHING --> PUBLISHED: Distribution completed
    PUBLISHING --> FAILED: Publishing failed
    FAILED --> [*]
    PUBLISHED --> [*]
```

Hai điểm cần nhớ:

- `VALIDATED` có nghĩa bundle đạt validation. Với `USER_MANAGED`, người có quyền vẫn phải vào Portal và chọn Publish.
- `PUBLISHED` mới là trạng thái Portal xác nhận deployment đã được phát hành lên Maven Central.

Không được xem `PENDING`, `VALIDATING` hoặc `PUBLISHING` là thành công cuối cùng. Đây là các trạng thái đang xử lý; pipeline cần tiếp tục chờ hoặc bàn giao theo chính sách, thay vì kết thúc với thông báo release đã xong.

## 3. Ba lựa chọn của waitUntil

Central Publishing Maven Plugin hỗ trợ ba giá trị `waitUntil`:

| Giá trị | Plugin chờ tới đâu? | Lỗi nào được phản ánh vào kết quả Maven? |
| --- | --- | --- |
| `uploaded` | Bundle đã được upload tới Central URL. | Chỉ lỗi upload; lỗi validation cần kiểm tra riêng trong Portal. |
| `validated` | Bundle đã upload và validation hoàn tất. | Lỗi upload và validation. |
| `published` | Bundle đã upload, validation và publish thành công. | Lỗi upload, validation hoặc publishing. |

Mặc định là:

```xml
<waitUntil>validated</waitUntil>
```

Do đó, cấu hình mặc định phù hợp để xác nhận bundle hợp lệ trước khi publish thủ công, nhưng **không xác nhận deployment đã được công bố**.

### Khi nào dùng uploaded?

Dùng `uploaded` khi chỉ cần biết Portal đã nhận bundle và một hệ thống khác sẽ theo dõi các bước tiếp theo. Đây là mức chờ sớm nhất; nếu Portal từ chối bundle ở validation, Maven job có thể đã kết thúc mà không phản ánh lỗi đó.

Không nên dùng `uploaded` làm điều kiện duy nhất để đánh dấu release thành công. Nếu tổ chức chọn mức này vì muốn pipeline bất đồng bộ, phải có một bước giám sát deployment độc lập theo dõi validation và publish.

### Khi nào dùng validated?

Dùng `validated` khi cần Portal xác nhận bundle đạt yêu cầu trước khi chuyển sang một bước phê duyệt. Đây là lựa chọn mặc định và thường phù hợp với quy trình manual publish.

Kết quả job ở mốc này nên được diễn giải là:

```text
Upload: successful
Validation: passed
Publication: awaiting manual approval
```

### Khi nào dùng published?

Dùng `published` khi pipeline cần chờ đến khi Portal xác nhận deployment đã được phát hành. Giá trị này yêu cầu bật `autoPublish=true`; nếu không, deployment có thể dừng ở `VALIDATED` và không bao giờ đạt `PUBLISHED` nếu không có người thao tác.

## 4. Kết hợp autoPublish và waitUntil đúng cách

Hai cấu hình này kiểm soát hai việc khác nhau:

- `autoPublish` quyết định Portal có tự publish sau khi validation đạt hay cần người dùng xác nhận.
- `waitUntil` quyết định Maven job chờ đến trạng thái nào trước khi kết thúc.

Ma trận kết hợp:

| autoPublish | waitUntil | Hành vi | Pipeline có thể kết luận Published khi thành công? |
| --- | --- | --- | --- |
| `false` | `uploaded` | Chờ upload; validation và publish còn ở phía sau. | Không. |
| `false` | `validated` | Chờ validation; sau đó cần thao tác Publish thủ công. | Không. |
| `false` | `published` | Không phù hợp: automatic publish chưa bật nên deployment không tự đi tới trạng thái yêu cầu. | Không. |
| `true` | `uploaded` | Chờ upload rồi có thể kết thúc trong khi validation/publish tiếp tục. | Không. |
| `true` | `validated` | Chờ validation; auto-publish có thể đang tiếp tục sau mốc này. | Không. |
| `true` | `published` | Chờ upload, validation và automatic publish hoàn tất. | Có, nếu plugin kết thúc thành công ở trạng thái này. |

### Quy trình manual publish

Cấu hình:

```xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <autoPublish>false</autoPublish>
    <waitUntil>validated</waitUntil>
</configuration>
```

Quy trình pipeline:

1. Chạy `mvn deploy` và chờ validation.
2. Ghi nhận deployment ID, deployment name và kết quả validation.
3. Đánh dấu stage là `VALIDATED`, chưa phải `PUBLISHED`.
4. Yêu cầu người có quyền vào Portal kiểm tra deployment và chọn Publish.
5. Một bước theo dõi riêng kiểm tra deployment đến `PUBLISHED` hoặc `FAILED`.
6. Chỉ khi đạt `PUBLISHED`, cập nhật release record thành Published và chạy consumer verification.

Cách này phù hợp khi cần người duyệt bundle trước khi công bố.

### Quy trình automatic publish

Cấu hình:

```xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <autoPublish>true</autoPublish>
    <waitUntil>published</waitUntil>
</configuration>
```

Sau khi validation thành công, Portal tự chuyển deployment sang publishing. Plugin tiếp tục chờ tới `PUBLISHED`; nếu upload, validation hoặc publish thất bại, kết quả Maven phản ánh lỗi tương ứng.

Chỉ bật automatic publishing khi các kiểm soát trước release đã đạt: source/tag được duyệt, bundle đã chuẩn bị, POM/chữ ký đầy đủ, namespace và quyền hợp lệ, secret được bảo vệ, và nhóm chấp nhận việc release tự động sau validation.

## 5. Vì sao BUILD SUCCESS có thể báo quá sớm?

Một số cấu hình phổ biến dễ tạo ra kết luận sai:

| Cấu hình hoặc cách vận hành | Vì sao có thể báo sớm? | Cách diễn giải đúng |
| --- | --- | --- |
| Dùng mặc định `waitUntil=validated` nhưng đặt tên job “Publish release” | Job kết thúc ở validation, manual publish chưa xảy ra. | Đổi tên stage thành “Upload and validate” hoặc thêm bước publish. |
| Dùng `waitUntil=uploaded` | Plugin không đợi validation; lỗi validation có thể chưa được phản ánh. | Cần poll trạng thái và xử lý validation riêng. |
| Bật `autoPublish=true` nhưng giữ `waitUntil=validated` | Maven có thể kết thúc ngay khi validation đạt, trong lúc publishing vẫn đang chạy. | Dùng `waitUntil=published` nếu job cần xác nhận publication cuối. |
| Manual publish nhưng không có người chịu trách nhiệm bấm Publish | Deployment nằm ở `VALIDATED` vô thời hạn cho tới khi có thao tác. | Có approval owner và bước theo dõi rõ ràng. |
| Chỉ kiểm tra HTTP upload response | HTTP response xác nhận upload/deployment ID, không xác nhận validation/publish. | Poll deployment state. |
| Job timeout rồi tự chạy lại `mvn deploy` | Lần trước có thể đã tạo deployment và đang tiếp tục xử lý. | Tra cứu deployment ID trước khi retry; tránh gửi trùng release. |
| Chỉ kiểm tra Maven Central Search | Index tìm kiếm có thể cập nhật khác thời điểm repository phân phối artifact. | Sau `PUBLISHED`, kiểm tra URL artifact trực tiếp và consumer resolve. |

**BUILD SUCCESS chỉ có ý nghĩa trong phạm vi các bước mà lệnh đã chờ và kiểm tra.** Đọc cấu hình `autoPublish`, `waitUntil` và log của plugin trước khi kết luận release đã hoàn tất.

## 6. Thiết lập thời gian chờ và chu kỳ polling

Plugin cung cấp hai tùy chọn liên quan:

| Tùy chọn | Mặc định | Giới hạn tài liệu | Ý nghĩa |
| --- | --- | --- | --- |
| `waitMaxTime` | 1800 giây (30 phút) | Không được nhỏ hơn 1800 giây. | Thời gian tối đa plugin chờ đạt trạng thái `waitUntil`. |
| `waitPollingInterval` | 5 giây | Không được nhỏ hơn 5 giây. | Khoảng cách giữa các lần plugin kiểm tra trạng thái. |

Ví dụ cấu hình:

```xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <autoPublish>true</autoPublish>
    <waitUntil>published</waitUntil>
    <waitMaxTime>3600</waitMaxTime>
    <waitPollingInterval>10</waitPollingInterval>
</configuration>
```

Ví dụ này cho phép chờ tối đa 60 phút và kiểm tra mỗi 10 giây. Chọn thời gian dựa trên SLA và lịch sử phát hành của dự án; không giảm polling interval dưới mức plugin cho phép chỉ để pipeline phản hồi nhanh hơn.

### Timeout không đồng nghĩa deployment FAILED

Nếu thời gian chờ của plugin kết thúc trước khi deployment đạt trạng thái mục tiêu, pipeline chưa có bằng chứng rằng trạng thái cuối đã đạt. Tình huống này khác với `FAILED` do Portal trả về.

Khi timeout:

1. Giữ trạng thái pipeline là `WAIT_TIMEOUT` hoặc `PUBLICATION_NOT_CONFIRMED`.
2. Ghi lại deployment ID nếu log đã cung cấp.
3. Truy vấn trạng thái hiện tại trong Portal hoặc Publisher API.
4. Nếu vẫn `PENDING`, `VALIDATING` hoặc `PUBLISHING`, tiếp tục theo dõi theo chính sách.
5. Nếu `VALIDATED` trong manual mode, chuyển sang bước approval.
6. Nếu `FAILED`, đọc lỗi chi tiết và sửa nguyên nhân.
7. Nếu `PUBLISHED`, cập nhật release record dù lệnh chờ ban đầu đã timeout, đồng thời lưu bằng chứng.

Không tự động chạy lại toàn bộ `mvn deploy` chỉ vì client timeout. Upload trước đó có thể đã được Portal nhận và xử lý bất đồng bộ. Kiểm tra deployment ID/trạng thái trước khi quyết định retry.

## 7. Theo dõi trạng thái qua Central Publisher API

Khi cần tách thời gian chờ khỏi lệnh Maven, có thể dùng Publisher API để truy vấn deployment state. Endpoint status dùng phương thức **POST** với query parameter `id`:

```text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
Authorization: Bearer <base64(username:password)>
```

Cặp token username/password được nối bằng dấu hai chấm rồi Base64-encode theo hướng dẫn Sonatype. Base64 không phải mã hóa; không in header hoặc giá trị token vào log.

Ví dụ truy vấn một deployment đã biết:

```bash
curl --silent --show-error --fail \
  --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$CENTRAL_DEPLOYMENT_ID"
```

Response có thể chứa:

```json
{
  "deploymentId": "12345678-1234-1234-1234-123456789abc",
  "deploymentName": "com.acme:retry-client:1.6.0",
  "deploymentState": "PUBLISHED",
  "purls": [
    "pkg:maven/com.acme/retry-client@1.6.0"
  ]
}
```

Dữ liệu trên chỉ minh họa cấu trúc response. Trong thực tế, lưu deployment ID được trả về khi upload và kiểm tra trường `deploymentState`. Nếu state là `FAILED`, đọc thêm trường `errors` để xác định nguyên nhân.

### Ví dụ polling có giới hạn

Một job theo dõi riêng có thể poll deployment ID sau manual approval hoặc khi pipeline chính chạy bất đồng bộ. Ví dụ Bash dưới đây minh họa cách dừng ở `PUBLISHED`, `FAILED` hoặc timeout:

```bash
set +x

attempt=0
max_attempts=360

while [ "$attempt" -lt "$max_attempts" ]; do
  response="$(curl --silent --show-error --fail \
    --request POST \
    --header "Authorization: Bearer $CENTRAL_AUTH" \
    "https://central.sonatype.com/api/v1/publisher/status?id=$CENTRAL_DEPLOYMENT_ID")"

  state="$(printf '%s' "$response" | jq -r '.deploymentState // "UNKNOWN"')"
  printf 'Deployment state: %s\n' "$state"

  case "$state" in
    PUBLISHED)
      echo "Publication completed"
      exit 0
      ;;
    FAILED)
      printf '%s\n' "$response" | jq -c '.errors // []'
      exit 1
      ;;
    PENDING|VALIDATING|VALIDATED|PUBLISHING)
      ;;
    *)
      echo "Unknown deployment state"
      exit 2
      ;;
  esac

  attempt=$((attempt + 1))
  sleep 10
done

echo "Timed out waiting for publication; deployment state is not confirmed"
exit 3
```

Với chu kỳ 10 giây và 360 lần kiểm tra, ví dụ chờ tối đa khoảng một giờ. Script yêu cầu `curl`, `jq`, biến `CENTRAL_AUTH` và `CENTRAL_DEPLOYMENT_ID` được cung cấp an toàn. Trong pipeline thực tế, cần quản lý retry cho lỗi mạng/HTTP tạm thời, phân biệt lỗi xác thực với timeout, và tránh in response chứa thông tin không nên công khai.

Script trả exit code khác nhau cho `FAILED`, state không xác định và timeout. Nhờ vậy, hệ thống CI có thể phân biệt publication thất bại với publication chưa có kết luận. Không coi mọi trạng thái khác `PUBLISHED` là lỗi terminal; các state đang xử lý cần được theo dõi tiếp.

## 8. Thiết kế pipeline cho manual approval

Với manual publish, một job Maven có thể kết thúc ở `VALIDATED`, sau đó cần một approval gate và bước theo dõi tiếp. Có thể tổ chức như sau:

```mermaid
flowchart TD
    A[Build, test và ký bundle] --> B[mvn deploy: waitUntil validated]
    B --> C{Portal state}
    C -- FAILED --> D[Fail release và điều tra]
    C -- VALIDATED --> E[Manual approval]
    E -- Rejected --> F[Drop deployment hoặc dừng theo chính sách]
    E -- Approved --> G[Người có quyền Publish trên Portal]
    G --> H[Poll status API]
    H --> I{State}
    I -- PUBLISHING --> H
    I -- PUBLISHED --> J[Mark release complete]
    I -- FAILED --> D
```

Trách nhiệm nên được phân định:

- **Maven job:** build, test, ký, upload và chờ validation.
- **Approver:** review deployment và chấp thuận publish.
- **Portal publisher:** tài khoản có quyền thực hiện Publish.
- **Status monitor:** kiểm tra trạng thái đến `PUBLISHED` hoặc `FAILED`.
- **Release recorder:** ghi version, deployment ID, trạng thái và bằng chứng cuối.

Không gắn bước Publish thủ công vào một tài khoản bot không có người chịu trách nhiệm. Nếu dùng API để thực hiện publish, cần thiết kế quyền, approval và audit theo tài liệu Portal; việc gọi API publish là hành động phát hành thật, không phải phép kiểm tra trạng thái.

## 9. Thiết kế pipeline cho automatic publish

Nếu nhóm chọn auto-publish, pipeline có thể chờ toàn bộ chu trình trong một job:

```mermaid
flowchart TD
    A[Release tag đã được duyệt] --> B[Build và test]
    B --> C[Kiểm tra POM, sources, Javadoc, signatures]
    C --> D[mvn deploy: autoPublish=true, waitUntil=published]
    D --> E{Maven result}
    E -- Success --> F[Kiểm tra PUBLISHED và lưu deployment ID]
    E -- Failure --> G[Đọc Portal errors và xử lý]
    F --> H[Consumer smoke test]
    H --> I{Artifact resolve và test đạt?}
    I -- Yes --> J[Mark release complete]
    I -- No --> K[Incident/compatibility investigation]
```

Cấu hình:

```xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>0.12.0</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
        <autoPublish>true</autoPublish>
        <waitUntil>published</waitUntil>
        <waitMaxTime>3600</waitMaxTime>
        <waitPollingInterval>10</waitPollingInterval>
    </configuration>
</plugin>
```

Nếu Maven trả về thành công sau khi chờ `published`, deployment đã đạt trạng thái cuối của Portal theo plugin. Tuy vậy, nhóm vẫn nên thực hiện consumer smoke test và lưu kết quả. Có thể cần retry ngắn khi URL repository công khai chưa phản hồi ngay sau khi Portal báo PUBLISHED; retry đó là kiểm tra khả năng phân phối, không phải upload lại bundle.

## 10. Xác minh artifact sau trạng thái PUBLISHED

`PUBLISHED` cho biết Portal đã đưa deployment lên Maven Central. Một bước sau đó nên kiểm tra các URL theo Maven Repository Layout:

```text
https://repo.maven.apache.org/maven2/com/acme/retry-client/1.6.0/retry-client-1.6.0.pom
https://repo.maven.apache.org/maven2/com/acme/retry-client/1.6.0/retry-client-1.6.0.jar
```

Đây là URL minh họa cho GAV `com.acme:retry-client:1.6.0`. Có thể kiểm tra bằng:

```bash
curl --fail --silent --show-error --output /dev/null \
  --write-out '%{http_code}\n' \
  https://repo.maven.apache.org/maven2/com/acme/retry-client/1.6.0/retry-client-1.6.0.pom
```

Nếu chưa truy cập được ngay, retry với backoff và giới hạn thời gian. Không lấy kết quả tìm kiếm Central Search làm điều kiện duy nhất vì chỉ mục tìm kiếm và khả năng tải artifact trực tiếp có thể cập nhật ở các thời điểm khác nhau.

Sau khi POM/JAR tải được, tạo consumer độc lập dùng GAV release và chạy `mvn verify` hoặc Gradle tương ứng. Consumer test cần xác nhận dependency bắc cầu resolve, API compile và smoke test runtime. Đây là bước xác minh người dùng có thể sử dụng release trong môi trường thực tế.

## 11. Lỗi thường gặp và cách phản hồi

| Triệu chứng | Diễn giải | Hành động |
| --- | --- | --- |
| `BUILD SUCCESS`, state `VALIDATED` | Bundle đạt validation, manual publish chưa diễn ra. | Thực hiện approval và Publish; tiếp tục poll đến PUBLISHED. |
| `BUILD SUCCESS`, state `PENDING`/không có state cuối | Pipeline chỉ chờ upload hoặc không theo dõi đúng deployment. | Tra deployment ID và tiếp tục poll; không gắn nhãn release complete. |
| `FAILED` trong validation | Bundle không đạt yêu cầu. | Đọc Portal errors, sửa bundle, tạo deployment mới theo version/release plan. |
| `FAILED` trong publishing | Portal gặp lỗi khi phân phối. | Giữ deployment ID, kiểm tra lỗi và trạng thái Portal; không tự upload lại ngay. |
| Plugin timeout nhưng Portal đang `PUBLISHING` | Client đã hết thời gian chờ, deployment vẫn chạy. | Theo dõi deployment hiện tại; chỉ đánh dấu complete khi PUBLISHED. |
| `waitUntil=published` nhưng deployment dừng ở `VALIDATED` | Có thể chưa bật autoPublish hoặc chế độ publish không phù hợp. | Kiểm tra `autoPublish=true` và cấu hình Portal. |
| `waitUntil=uploaded` nhưng Portal báo validation fail | Mức chờ chỉ kiểm tra upload. | Đổi sang `validated` hoặc poll status API sau upload. |
| API trả `401` | Token sai/hết hạn/đã thu hồi hoặc header không đúng. | Kiểm tra user token và cách tạo Bearer header; không log secret. |
| API trả `403` | Account xác thực được nhưng không có quyền thao tác/namespace. | Kiểm tra namespace permission và tài khoản. |
| Artifact chưa tải được dù state PUBLISHED | Repository công khai có thể cần thời gian phân phối hoặc URL/GAV bị tính sai. | Kiểm tra URL trực tiếp, retry có giới hạn và đối chiếu deployment PURLs. |
| Job retry tạo deployment trùng | Pipeline không truy vấn deployment trước đó sau timeout. | Lưu deployment ID và kiểm tra trạng thái trước retry. |

Khi một lần chờ thất bại, giữ lại deployment ID và trạng thái cuối cùng quan sát được. Đây là dữ liệu quan trọng để tránh tạo bản upload trùng, đồng thời giúp phân biệt lỗi của Maven client với lỗi xử lý trên Portal.

## 12. Bài thực hành: chọn mốc chờ cho từng chính sách release

Một nhóm có hai pipeline:

- **Pipeline A:** phát hành thư viện nội bộ của tổ chức ra Maven Central theo cơ chế manual approval. Người quản lý phải review deployment trước khi Publish.
- **Pipeline B:** phát hành thư viện public từ tag đã duyệt, tất cả kiểm tra tự động đã đạt và tổ chức cho phép auto-publish.

Cấu hình ban đầu của cả hai:

```xml
<autoPublish>false</autoPublish>
<waitUntil>validated</waitUntil>
```

Một lần chạy Pipeline A kết thúc `BUILD SUCCESS`, Portal hiển thị `VALIDATED`. Pipeline B cũng kết thúc `BUILD SUCCESS`, Portal hiển thị `VALIDATED`, nhưng nhóm muốn hệ thống chỉ báo release thành công sau khi đã public.

**Câu hỏi:**

1. Pipeline A có thể đánh dấu release là Published ngay sau `mvn deploy` không?
2. Pipeline A cần thêm bước nào để xác nhận hoàn tất?
3. Pipeline B cần đổi hai cấu hình nào?
4. Nếu Pipeline B timeout khi Portal đang ở `PUBLISHING`, có nên upload lại bundle không?
5. Nếu deployment đã `PUBLISHED` nhưng URL POM chưa tải được ngay, cần làm gì?

**Hướng giải:**

1. Không. `VALIDATED` chỉ xác nhận bundle đạt validation; manual publish vẫn chưa xảy ra.
2. Giao deployment cho approver, thực hiện Publish trên Portal, sau đó poll deployment đến `PUBLISHED` hoặc `FAILED`.
3. Bật `autoPublish=true` và đặt `waitUntil=published`. Khi đó Maven job chờ toàn bộ chu trình.
4. Không. Timeout không chứng minh deployment thất bại. Dùng deployment ID truy vấn trạng thái; tiếp tục theo dõi nếu còn `PUBLISHING`.
5. Kiểm tra URL/GAV và retry tải POM với backoff trong thời gian giới hạn; sau khi tải được, chạy consumer smoke test. Không upload lại release đã Published.

## 13. Checklist để pipeline báo đúng trạng thái

| Hạng mục | Điều kiện đạt |
| --- | --- |
| Publish mode | Manual hay automatic được chọn rõ và khớp chính sách approval. |
| `waitUntil` | `validated` cho manual gate; `published` với `autoPublish=true` nếu cần chờ release cuối. |
| Upload-only | Nếu dùng `uploaded`, có bước kiểm tra validation/publish độc lập. |
| Deployment ID | Được lưu từ log/API để theo dõi sau timeout hoặc khi job bất đồng bộ. |
| Trạng thái trung gian | `PENDING`, `VALIDATING`, `VALIDATED`, `PUBLISHING` không bị gắn nhãn Published. |
| FAILED | Đọc trường lỗi và kết thúc job với trạng thái thất bại cần điều tra. |
| Timeout | Được ghi là chưa xác nhận, không tự suy ra FAILED hoặc PUBLISHED. |
| Polling | Có chu kỳ, thời gian tối đa và retry cho lỗi mạng tạm thời. |
| Manual approval | Có approver, người Publish và bước poll sau approval. |
| Auto publish | Chỉ bật khi release gate và quyền CI đã được kiểm soát. |
| Consumer verification | Sau PUBLISHED, POM/JAR tải được và dự án độc lập sử dụng được. |
| Release record | Ghi GAV, deployment ID, trạng thái, thời điểm và bằng chứng kiểm tra. |

Một pipeline phát hành đáng tin cậy phải báo đúng mốc mà nó đã xác minh. `uploaded` xác nhận Portal nhận bundle, `validated` xác nhận bundle đạt kiểm tra, còn `published` xác nhận deployment đã được công bố. Kết hợp đúng `autoPublish`, `waitUntil`, timeout và theo dõi deployment ID sẽ giúp CI/CD không kết thúc quá sớm, không upload lặp khi client timeout và chỉ đánh dấu release hoàn tất khi đã có bằng chứng phù hợp.

## Tài liệu chính thức

- [Sonatype – Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — `autoPublish`, `waitUntil`, `waitMaxTime`, `waitPollingInterval` và hành vi plugin.
- [Sonatype – Publishing by Using the Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — trạng thái deployment, cách truy vấn deployment ID và ý nghĩa từng state.
- [Sonatype – Central Publisher Portal](https://central.sonatype.org/publish/publish-portal/) — thao tác manual publish và quản lý deployments.
- [Sonatype – Requirements](https://central.sonatype.org/publish/requirements/) — các điều kiện bundle trước khi validation.
