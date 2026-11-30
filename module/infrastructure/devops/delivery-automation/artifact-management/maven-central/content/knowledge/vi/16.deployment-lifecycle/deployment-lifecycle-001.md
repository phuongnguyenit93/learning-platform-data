# Phân biệt bundle đã tải lên, đã được thẩm định và đã công khai

Khi phát hành thư viện JVM qua Maven Central, việc gửi một bundle lên Central Publisher Portal mới chỉ bắt đầu vòng đời triển khai. Portal tiếp nhận bundle, kiểm tra cấu trúc và yêu cầu phát hành, sau đó chờ người phát hành hoặc chính sách tự động quyết định công khai. Vì vậy, **đã tải lên**, **đã được thẩm định** và **đã công khai** là ba trạng thái khác nhau.

Nếu nhầm lẫn chúng, pipeline có thể báo thành công trong khi consumer chưa tải được artifact; nhóm cũng có thể bỏ qua lỗi validation hoặc công khai một phiên bản chưa được review. Bài học này giải thích vòng đời deployment của Central Portal, ý nghĩa các trạng thái API, cách kiểm tra và xử lý từng giai đoạn.

Bài học thuộc chương **Vòng đời triển khai** của module quản lý artifact Maven Central. Module giúp người học nắm quy trình sử dụng và xuất bản thư viện JVM, từ định danh GAV, chuẩn bị POM, ký artifact đến kiểm chứng bản phát hành bằng Maven, Gradle và CI/CD.

Sau bài học, bạn có thể:

- Phân biệt bundle, deployment, artifact Maven và tọa độ GAV.
- Mô tả các trạng thái `PENDING`, `VALIDATING`, `VALIDATED`, `PUBLISHING`, `PUBLISHED` và `FAILED`.
- Giải thích khác biệt giữa `USER_MANAGED` và `AUTOMATIC`.
- Theo dõi deployment bằng Central Portal UI hoặc Publisher API.
- Xử lý validation failure, publish failure và kiểm tra artifact sau khi công khai.
- Lưu hồ sơ phát hành để truy xuất deployment và bằng chứng kiểm chứng về sau.

## 1. Bundle, deployment và artifact là gì?

Ba thuật ngữ này mô tả ba cấp độ khác nhau:

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
Artifact | Một thành phần Maven có tọa độ và file cụ thể | `com.acme.platform:date-utils:1.2.0` |
Bundle | Gói archive chứa một hoặc nhiều component cùng các file cần thiết | `central-bundle.zip` |
Deployment | Một lần gửi bundle lên Central Portal để xử lý | Một deployment có `deploymentId` riêng |

Một bundle có thể chứa nhiều component, chẳng hạn thư viện chính, parent POM hoặc BOM của cùng một lần phát hành nhiều module. Mỗi component có thể có POM, JAR, sources JAR, Javadoc JAR, chữ ký và checksum theo yêu cầu.

Ví dụ cấu trúc bundle sau khi giải nén:

```text
central-bundle/
└── com/
    └── acme/
        └── platform/
            └── date-utils/
                └── 1.2.0/
                    ├── date-utils-1.2.0.pom
                    ├── date-utils-1.2.0.pom.asc
                    ├── date-utils-1.2.0.jar
                    ├── date-utils-1.2.0.jar.asc
                    ├── date-utils-1.2.0-sources.jar
                    ├── date-utils-1.2.0-sources.jar.asc
                    ├── date-utils-1.2.0-javadoc.jar
                    └── date-utils-1.2.0-javadoc.jar.asc
```

Đây là ví dụ minh họa cho Maven Repository Layout; bundle thật cần có các checksum và file bổ sung mà quy trình phát hành yêu cầu. Một bundle có thể chứa nhiều thư mục GAV, không chỉ một artifact.

Khi upload được tiếp nhận, Portal trả về một **deployment ID**. ID này nhận diện lần upload, không phải GAV của thư viện. Phản hồi deployment có thể cung cấp thêm deployment name và các package URL (PURL) để xác định component chứa trong bundle.

## 2. Ba mốc quan trọng trong vòng đời

Ở mức khái niệm, một deployment đi qua ba mốc:

1. **Uploaded — đã tải lên:** Portal đã nhận bundle và tạo deployment để xử lý. Việc này chưa chứng minh nội dung hợp lệ.
2. **Validated — đã thẩm định:** Portal đã kiểm tra bundle và không phát hiện lỗi validation. Nếu dùng chế độ người dùng quản lý, deployment đang chờ người phát hành chọn publish.
3. **Published — đã công khai:** Portal đã chuyển artifact lên Maven Central. Consumer có thể bắt đầu resolve artifact sau khi repository đồng bộ và đường dẫn công khai khả dụng.

```text
Chuẩn bị bundle
      |
      v
Upload được tiếp nhận
      |
      v
PENDING -> VALIDATING
                  |
          +-------+-------+
          |               |
        FAILED         VALIDATED
                          |
                  USER_MANAGED
                     Publish
                          |
                    PUBLISHING
                          |
                      PUBLISHED

AUTOMATIC: VALIDATING thành công -> PUBLISHING -> PUBLISHED
```

Sơ đồ là luồng khái quát. Khi dùng automatic publishing, deployment có thể chuyển tiếp qua validation sang publishing mà không chờ thao tác Publish thủ công; không nên xây automation dựa trên giả định mọi deployment đều dừng ở trạng thái `VALIDATED`.

## 3. Các trạng thái deployment trong Publisher API

Central Publisher API trả trường `deploymentState`. Các trạng thái được tài liệu hóa như sau:

| Trạng thái | Ý nghĩa | Việc cần làm |
|---|---|---|
`PENDING` | Bundle đã được upload và đang chờ dịch vụ validation xử lý | Ghi nhận deployment ID và tiếp tục theo dõi |
`VALIDATING` | Dịch vụ đang kiểm tra bundle | Chờ kết quả; chưa publish |
`VALIDATED` | Bundle đã qua validation và chờ người dùng publish thủ công | Review deployment, sau đó chọn Publish nếu được phê duyệt |
`PUBLISHING` | Deployment đã được publish thủ công hoặc tự động và đang được chuyển lên Maven Central | Chờ quá trình hoàn tất |
`PUBLISHED` | Deployment đã được upload thành công lên Maven Central | Hậu kiểm URL, GAV, chữ ký và khả năng tải |
`FAILED` | Deployment gặp lỗi; phản hồi có thể chứa trường `errors` | Đọc lỗi, lưu bằng chứng, sửa nguyên nhân và gửi deployment phù hợp |

Điểm quan trọng:

- `PENDING` không có nghĩa Portal đã xác nhận bundle hợp lệ.
- `VALIDATING` là trạng thái xử lý, chưa phải kết quả.
- `VALIDATED` cho biết kiểm tra đã đạt, nhưng với chế độ thủ công artifact vẫn chưa công khai.
- `PUBLISHING` chưa phải `PUBLISHED`; việc đồng bộ lên repository còn đang diễn ra.
- `PUBLISHED` là trạng thái kết thúc thành công của deployment trong API.
- `FAILED` có thể xuất hiện do validation hoặc lỗi khi publish; cần đọc thông tin lỗi cụ thể.

Tên trạng thái trên là giá trị của trường API `deploymentState`. UI có thể trình bày nhãn hoặc thông tin bổ sung khác, nhưng khi tự động hóa nên dựa vào hợp đồng API và tài liệu hiện hành.

## 4. Upload được tiếp nhận chưa có nghĩa là đã validation

Central Portal hỗ trợ upload bundle qua Publisher API hoặc giao diện web. API upload dùng endpoint:

```text
POST /api/v1/publisher/upload
```

Yêu cầu gửi bundle dưới dạng multipart form với một phần tên `bundle`. API trả về deployment ID khi tiếp nhận upload thành công. Ví dụ lệnh dưới đây minh họa cấu trúc request; `CENTRAL_AUTH_B64` là credential đã được tạo theo hướng dẫn user token và cần lấy từ secret store:

```sh
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
  --form bundle=@central-bundle.zip \
  "https://central.sonatype.com/api/v1/publisher/upload"
```

Phản hồi thành công thường có HTTP `201` và nội dung là deployment ID. Đây là xác nhận Portal đã nhận yêu cầu upload và tạo deployment. Dịch vụ validation có thể chưa bắt đầu hoặc vẫn đang chạy.

Một số điểm cần xác nhận trước upload:

- Bundle là archive hợp lệ, giải nén được và tuân thủ Maven Repository Layout.
- Mỗi component có đúng GAV và POM.
- Các artifact cần thiết, chữ ký và checksum được đưa vào bundle.
- Namespace tương ứng đã được xác minh.
- Kích thước và định dạng archive đáp ứng giới hạn Portal hiện hành.

Không dùng mã HTTP upload hoặc dòng `BUILD SUCCESS` của Gradle/Maven làm bằng chứng rằng artifact đã công khai.

## 5. Manual publishing và automatic publishing

Portal cho phép chọn cách xử lý deployment khi upload:

| Chế độ | Hành vi sau validation thành công | Khi phù hợp |
|---|---|---|
`USER_MANAGED` | Deployment chuyển sang `VALIDATED` và chờ người dùng publish | Cần review trước khi công khai, release có phê duyệt hoặc mới triển khai quy trình |
`AUTOMATIC` | Portal tự chuyển deployment sang bước publish sau khi validation đạt | Pipeline đã được kiểm thử và tổ chức cho phép công khai tự động |

Nếu không chỉ định `publishingType`, Publisher API dùng `USER_MANAGED` làm mặc định. Với `AUTOMATIC`, deployment có thể chuyển từ `VALIDATING` sang `PUBLISHING` mà không có bước chờ `VALIDATED` cho người dùng bấm Publish.

### Manual publishing

Luồng thủ công:

1. Upload bundle.
2. Theo dõi cho tới khi trạng thái là `VALIDATED`.
3. Mở deployment trên Central Portal và xem danh sách component cùng validation result.
4. Đối chiếu GAV, POM, artifact, chữ ký và checksum với release đã phê duyệt.
5. Chọn **Publish** trên Portal hoặc gọi Publisher API nếu quy trình tự động hóa được cấp quyền.
6. Theo dõi `PUBLISHING` tới khi `PUBLISHED`.

### Automatic publishing

Với `AUTOMATIC`, Portal tự publish sau khi validation thành công. Cách này giảm thao tác thủ công nhưng làm tăng yêu cầu đối với cổng kiểm soát trước upload:

- Tag/version phát hành phải được phê duyệt.
- Artifact phải được build, kiểm tra và ký trước khi upload.
- Secret chỉ được cấp cho job release đáng tin cậy.
- Quy trình review POM, namespace và bundle phải hoàn tất trước task publish.
- Cần có cảnh báo khi deployment chuyển `FAILED`.

Không bật automatic chỉ để rút ngắn thời gian release. Chỉ sử dụng khi tổ chức đã chấp nhận chính sách tự động công khai và có cách ngăn build không được phê duyệt sử dụng credential.

## 6. Theo dõi deployment bằng Publisher API

Sau upload, giữ lại deployment ID. Để xem trạng thái, Publisher API cung cấp endpoint:

```text
POST /api/v1/publisher/status?id=<deploymentId>
```

Ví dụ:

```sh
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
```

Credential cần được tạo từ user token theo hướng dẫn Central Portal. Không ghi token hoặc chuỗi authorization vào log, script công khai hay tài liệu release.

Phản hồi có thể chứa:

```json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentName": "date-utils-1.2.0",
  "deploymentState": "VALIDATED",
  "purls": [
    "pkg:maven/com.acme.platform/date-utils@1.2.0"
  ]
}
```

Các giá trị trong JSON là ví dụ. Trường `purls` giúp liên kết deployment với package/component trong bundle; deployment ID không thay thế tọa độ GAV.

### Polling có kiểm soát

Pipeline có thể gọi status endpoint theo chu kỳ với khoảng chờ hợp lý và thời hạn tối đa:

1. Lưu deployment ID sau upload.
2. Gọi status endpoint sau một khoảng chờ.
3. Nếu `PENDING`, `VALIDATING` hoặc `PUBLISHING`, tiếp tục chờ trong giới hạn thời gian.
4. Nếu `VALIDATED`, chuyển sang bước review/publish theo chế độ.
5. Nếu `PUBLISHED`, đánh dấu deployment hoàn tất và chạy hậu kiểm.
6. Nếu `FAILED`, lưu trường `errors`, dừng quy trình và gửi cảnh báo.

Không polling liên tục với tần suất quá cao. Nếu hết thời gian chờ, ghi nhận deployment vẫn đang xử lý và tiếp tục theo dõi sau; timeout ở client không tự chứng minh deployment thất bại.

## 7. Publish hoặc drop deployment đã validation

Với deployment `USER_MANAGED` đã đạt `VALIDATED`, có thể yêu cầu publish qua API:

```text
POST /api/v1/publisher/deployment/<deploymentId>
```

Ví dụ:

```sh
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID"
```

Yêu cầu này đưa deployment sang `PUBLISHING`; tiếp tục kiểm tra status cho tới khi `PUBLISHED` hoặc `FAILED`.

### Drop deployment

API cũng cho phép xóa deployment chưa công khai bằng:

```text
DELETE /api/v1/publisher/deployment/<deploymentId>
```

Theo tài liệu API, thao tác drop áp dụng cho deployment ở trạng thái `VALIDATED` hoặc `FAILED`. Ví dụ:

```sh
curl --request DELETE \
  --header "Authorization: Bearer $CENTRAL_AUTH_B64" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID"
```

Drop là thao tác loại bỏ deployment khỏi lịch sử làm việc của Portal. Trước khi drop:

- Lưu deployment ID, thời điểm, tên deployment và PURL.
- Tải hoặc lưu bundle, log và validation result cần thiết.
- Xác định deployment có cần giữ lại để điều tra hoặc yêu cầu hỗ trợ không.

**Nếu cần mở yêu cầu hỗ trợ cho deployment FAILED, không drop deployment đó trước.** Sonatype lưu ý các file của deployment thường hữu ích cho việc điều tra. Chỉ drop deployment lỗi sau khi đã giữ đủ bằng chứng và không còn nhu cầu hỗ trợ.

## 8. Đọc và xử lý trạng thái FAILED

`FAILED` là trạng thái lỗi, không phải một loại lỗi duy nhất. Phản hồi API có thể có trường `errors` chứa thông tin bổ sung; UI cũng hiển thị validation results hoặc lý do lỗi.

Phân biệt hai nhóm:

| Nhóm lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
Validation failure | Thiếu POM, sai metadata, thiếu chữ ký/checksum, cấu trúc archive không đúng | Sửa build/package tại nguồn, tạo bundle mới và upload thành deployment mới |
Publishing failure | Portal gặp lỗi khi chuyển deployment lên Maven Central, lỗi dịch vụ hoặc lỗi xử lý publication | Lưu deployment ID/log/error, kiểm tra trạng thái dịch vụ và liên hệ hỗ trợ nếu cần |

Quy trình xử lý:

1. Lấy trạng thái mới nhất và trường `errors`.
2. Xác định lỗi xuất hiện ở validation hay giai đoạn publishing.
3. Lưu bundle, log, deployment ID, GAV/PURL và thời điểm.
4. Sửa nguyên nhân trong build hoặc cấu hình.
5. Tạo và kiểm tra bundle mới; không chỉnh sửa âm thầm một bundle đã được ký.
6. Upload lại thành deployment mới và theo dõi từ đầu.

Nếu lỗi liên quan tới Central Portal hoặc không thể giải thích từ validation result, kiểm tra trang trạng thái dịch vụ và liên hệ Central Support với deployment ID. Không xóa deployment lỗi khi cần Sonatype điều tra.

## 9. VALIDATED không đồng nghĩa consumer đã dùng được

Khi trạng thái là `VALIDATED`, Portal đã chấp nhận nội dung bundle theo các kiểm tra của mình. Tuy nhiên, trong chế độ `USER_MANAGED`, deployment vẫn chờ Publish và chưa phải artifact công khai trên Maven Central.

Sau khi Publish, deployment chuyển `PUBLISHING`. Chỉ khi API trả `PUBLISHED` mới có thể xem là quá trình upload lên Maven Central đã hoàn tất theo trạng thái deployment. Dù vậy, pipeline nên thực hiện hậu kiểm thay vì chỉ dừng ở state:

- Dùng GAV/PURL để xác định đường dẫn artifact.
- Tải POM và JAR từ repository công khai.
- Kiểm tra nội dung POM, dependency và classifier.
- Xác minh chữ ký bằng public key đã được xác thực.
- So sánh checksum với bộ artifact đã ký trước upload.
- Thử resolve dependency bằng Maven hoặc Gradle trong một consumer test độc lập.

Ví dụ kiểm tra đường dẫn Maven Central:

```text
https://repo.maven.apache.org/maven2/com/acme/platform/date-utils/1.2.0/date-utils-1.2.0.pom
https://repo.maven.apache.org/maven2/com/acme/platform/date-utils/1.2.0/date-utils-1.2.0.jar
```

Đây là URL ví dụ cho GAV minh họa. Thay namespace, artifactId và version bằng giá trị của release thật. Nếu URL chưa có nội dung ngay sau khi `PUBLISHED`, kiểm tra trạng thái đồng bộ và thử lại theo khoảng chờ hợp lý; sau đó xác nhận consumer có thể tải artifact từ Central.

### Vì sao cần hậu kiểm?

`PUBLISHED` xác nhận deployment đã được tải lên Maven Central, nhưng hậu kiểm xác nhận những gì consumer thực sự nhận được:

| Hậu kiểm | Bằng chứng |
|---|---|
Đúng tọa độ | POM tải về có đúng groupId, artifactId, version |
Đúng nội dung | SHA-256 của file tải về khớp manifest staging |
Đúng chữ ký | Chữ ký detached xác minh thành công với public key tin cậy |
Đủ thành phần | Sources/Javadoc JAR và metadata cần thiết có thể tải |
Dùng được | Consumer Maven/Gradle resolve và build được |

## 10. Bản phát hành đã công khai không thể sửa tại chỗ

Maven Central áp dụng chính sách bất biến cho component đã publish: sau khi phát hành, không thể xóa, cập nhật hoặc thay đổi component đã công khai. Nếu POM, JAR hoặc metadata sai, không thể upload lại cùng GAV để ghi đè.

Quy trình xử lý sai sót:

1. Xác định phạm vi ảnh hưởng và thông báo cho maintainer/consumer nếu cần.
2. Sửa source, POM, build hoặc pipeline.
3. Tạo version mới theo chính sách versioning của dự án.
4. Build, kiểm tra, ký và upload deployment mới.
5. Publish và hậu kiểm version mới.
6. Cập nhật release notes và hướng dẫn consumer nâng cấp.

Không tăng version chỉ để che một lỗi vận hành chưa được hiểu rõ; trước tiên phải xác định nguyên nhân và bảo đảm version mới chứa đúng nội dung đã sửa. Nếu lỗi có ảnh hưởng bảo mật, xử lý theo quy trình security advisory của dự án.

## 11. Lưu hồ sơ deployment và lịch sử phát hành

Central Portal tự dọn các deployment cũ khỏi tab Deployments sau 90 ngày. Vì vậy, nhóm cần lưu hồ sơ release ở hệ thống nội bộ nếu cần audit dài hạn.

Mỗi release nên ghi:

| Trường | Nội dung cần lưu |
|---|---|
Deployment ID | UUID do Portal trả về sau upload |
Deployment name | Tên dễ nhận diện release |
GAV/PURL | Tọa độ của từng component trong bundle |
Publishing type | `USER_MANAGED` hoặc `AUTOMATIC` |
Trạng thái cuối | `PUBLISHED` hoặc `FAILED` và thời điểm |
Bundle | Archive cuối cùng đã upload, theo chính sách lưu trữ |
Validation result | Kết quả kiểm tra và trường lỗi nếu có |
Integrity evidence | Checksum, chữ ký và fingerprint khóa dùng để verify |
Approval | Người review và người cho phép publish nếu có |
Post-publish check | URL Central, kết quả tải xuống và consumer smoke test |

Không lưu token, private key hoặc passphrase trong hồ sơ release. Có thể lưu tham chiếu tới secret manager và fingerprint public key, nhưng credential bí mật phải được quản lý riêng.

## 12. Bài tập tự kiểm tra

**Bài 1.** API upload trả HTTP `201` và deployment ID. Artifact đã công khai chưa?

**Đáp án:** Chưa. Điều đó chỉ cho biết Portal đã tiếp nhận bundle và tạo deployment. Cần theo dõi validation, sau đó publish thủ công hoặc tự động và chờ trạng thái `PUBLISHED`.

**Bài 2.** Deployment ở `VALIDATED` với `USER_MANAGED`. Consumer đã resolve được artifact từ Maven Central chưa?

**Đáp án:** Chưa thể. Deployment đã qua validation nhưng đang chờ người dùng Publish. Chỉ sau khi chuyển qua `PUBLISHING` và đạt `PUBLISHED` mới kiểm tra đường dẫn công khai.

**Bài 3.** Deployment được gửi với `AUTOMATIC` và validation thành công. Có nhất thiết xuất hiện `VALIDATED` để người dùng bấm Publish không?

**Đáp án:** Không. Với `AUTOMATIC`, Portal tự chuyển sang giai đoạn publishing sau validation; pipeline không nên phụ thuộc vào thao tác manual hoặc webhook `VALIDATED`.

**Bài 4.** Deployment báo `FAILED` vì thiếu chữ ký. Nhóm nên làm gì?

**Đáp án:** Đọc lỗi, lưu deployment ID và bằng chứng, sửa quy trình ký để tạo bundle mới rồi upload lại. Nếu cần Sonatype hỗ trợ, không drop deployment FAILED trước khi gửi yêu cầu.

**Bài 5.** Deployment đạt `PUBLISHED`, nhưng consumer không resolve được artifact. Có thể dừng kiểm tra không?

**Đáp án:** Không. Cần kiểm tra PURL/GAV, đường dẫn repository, đồng bộ, POM và khả năng tải artifact; sau đó thử resolve từ một consumer Maven/Gradle độc lập.

## 13. Quy trình vận hành chuẩn

1. **Chuẩn bị bundle.** Hoàn tất POM, JAR, sources/Javadoc, chữ ký và checksum theo yêu cầu.
2. **Upload.** Gửi bundle lên Central Portal và lưu deployment ID.
3. **Theo dõi validation.** Quan sát `PENDING` và `VALIDATING`; xử lý `FAILED` nếu có.
4. **Review kết quả.** Khi `VALIDATED`, kiểm tra GAV, POM, artifact, signature và checksum.
5. **Publish.** Chọn Publish với `USER_MANAGED` hoặc để Portal tự xử lý với `AUTOMATIC`.
6. **Theo dõi đồng bộ.** Chờ `PUBLISHING` kết thúc và xác nhận `PUBLISHED`.
7. **Hậu kiểm.** Tải artifact từ Maven Central, xác minh checksum/chữ ký và thử resolve bằng consumer.
8. **Lưu hồ sơ.** Ghi deployment ID, PURL, bundle, validation, phê duyệt và kết quả hậu kiểm.

## Tài liệu tham khảo

- [Sonatype — Central Publisher Portal API](https://central.sonatype.org/publish/publish-portal-api/)
- [Sonatype — Central Publisher Portal Guide](https://central.sonatype.org/publish-ea/publish-ea-guide/)
- [Sonatype — Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/)
- [Sonatype — Deployment history cleanup](https://central.sonatype.org/faq/what-happened-to-my-deployments/)
- [Sonatype — Requirements for publishing](https://central.sonatype.org/publish/requirements/)

Điều cần ghi nhớ là **upload chỉ tạo deployment; validation chỉ xác nhận bundle đạt yêu cầu; publish mới đưa artifact lên Maven Central**. Hãy theo dõi đúng trạng thái, hậu kiểm nội dung tải xuống và lưu deployment ID cùng bằng chứng release để quy trình có thể truy xuất lâu dài.
