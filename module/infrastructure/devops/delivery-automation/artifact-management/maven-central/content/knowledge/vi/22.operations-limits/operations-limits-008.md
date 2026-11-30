# Theo dõi trạng thái dịch vụ và chuẩn bị thông tin khi cần hỗ trợ

## 1. Vì sao quy trình phát hành cần runbook vận hành?

Một release Maven Central có thể bị chậm hoặc thất bại vì nhiều nguyên nhân khác nhau: Portal đang gặp sự cố, mạng doanh nghiệp chặn kết nối, token hoặc quyền namespace không hợp lệ, deployment validation thất bại, archive quá lớn, giới hạn publishing bị chạm hoặc lưu lượng download bị rate limit. Các nguyên nhân này có biểu hiện gần giống nhau trong log CI nhưng cần cách xử lý khác nhau.

Ví dụ:

- Maven báo timeout khi tải dependency không tự động có nghĩa Maven Central đang ngừng hoạt động.
- Portal trả deployment ID sau upload không có nghĩa artifact đã được publish.
- HTTP 429 khi tải dependency là tín hiệu giới hạn lưu lượng tiêu thụ; nó khác giới hạn publishing theo số file, dung lượng release và số release mỗi tháng.
- HTTP 403 khi tải từ Central có thể là policy block; HTTP 403 khi gọi Publisher API cũng có thể là vấn đề quyền hoặc xác thực.

Một quy trình vận hành tốt cần bắt đầu bằng cách xác định đúng dịch vụ và thao tác đang lỗi, thu thập bằng chứng có thể tái hiện, kiểm tra hạn mức liên quan rồi mới liên hệ hỗ trợ. Việc này giúp nhóm tránh retry vô ích, giữ lại dữ liệu điều tra và giảm thời gian khôi phục.

Trong module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, bài học này tập trung vào vận hành Central Publisher Portal và Maven Central: theo dõi tình trạng dịch vụ, theo dõi usage limits, xử lý lỗi upload/consume và chuẩn bị một yêu cầu hỗ trợ đủ thông tin.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Tìm đúng status page cho Maven Central và phân biệt các thành phần dịch vụ.
2. Phân loại lỗi theo HTTP status, thao tác và giai đoạn deployment.
3. Kiểm tra trạng thái deployment bằng Portal UI hoặc Publisher API.
4. Theo dõi file count, release size và release count trong Usage Center.
5. Phân biệt publishing limits với consumption rate limits và upload archive size limit.
6. Chọn cách giảm usage, retry hoặc dừng pipeline phù hợp.
7. Thu thập log, egress IP, deployment ID và bước tái hiện để yêu cầu hỗ trợ.

## 2. Phân biệt các dịch vụ cần theo dõi

Maven Central là hệ sinh thái có nhiều endpoint và chức năng. Khi gặp lỗi, trước hết xác định thành phần đang được sử dụng:

| Thành phần | Vai trò | URL/status cần kiểm tra |
| --- | --- | --- |
| Central Repository CDN | Phục vụ POM, JAR, checksum, signature cho consumer | `https://repo.maven.apache.org/maven2`; status component CDN tại `https://status.maven.org/` |
| Central Publisher Portal | Đăng nhập, upload, validation, publish và quản lý deployment | `https://central.sonatype.com`; status component Portal |
| Publisher API | Upload bundle, kiểm tra trạng thái, publish/drop deployment | `https://central.sonatype.com/api/v1/publisher` |
| Central Search | Tìm kiếm và lập chỉ mục component | `https://search.maven.org` |
| Maven Central Usage Center | Xem publishing usage và các ngưỡng của organization | `https://central.sonatype.com/publishing/usage` |

Không dùng một dấu hiệu để kết luận tất cả dịch vụ đều tốt hoặc đều lỗi. Ví dụ, Search có thể chưa hiển thị release mới trong khi file artifact đã tải được từ CDN; Portal có thể hoạt động nhưng máy build không truy cập được CDN do proxy nội bộ.

### Status page chính thức

Mở `https://status.maven.org/` để xem trạng thái và lịch sử incident. Trang trạng thái tách các thành phần như:

- CDN phục vụ `repo1.maven.org`.
- Portal `central.sonatype.com`.
- Portal cho SNAPSHOT.
- Legacy Search `search.maven.org`.
- Cloudflare CDN/Cache.

Kiểm tra trạng thái của đúng component liên quan, thời gian bắt đầu/kết thúc incident và phần mô tả ảnh hưởng. Trang có thể gửi thông báo qua email, Slack, Atom hoặc RSS; nhóm vận hành có thể đăng ký kênh phù hợp để nhận cảnh báo.

Tài liệu Sonatype hướng dẫn kiểm tra `status.maven.org` trước, sau đó mới điều tra mạng nội bộ, sự cố Central hoặc việc IP bị chặn. https://central.sonatype.org/central-status/

## 3. Quy trình phân loại sự cố trước khi xử lý

Không bắt đầu bằng việc chạy lại toàn bộ pipeline. Hãy trả lời lần lượt:

1. **Thao tác nào lỗi?** Download dependency, tìm kiếm artifact, đăng nhập Portal, upload bundle, validation hay publish?
2. **Endpoint nào lỗi?** CDN, Portal, Search hay API?
3. **HTTP status nào được trả về?** 401, 403, 404, 429, 5xx hay timeout?
4. **Lỗi xảy ra ở đâu?** Một máy developer, một runner CI, toàn bộ organization hay một egress IP dùng chung?
5. **Status page có incident tương ứng không?**
6. **Usage Center có cảnh báo publishing limits không?**
7. **Lỗi có lặp lại sau khi thử từ một môi trường mạng khác được kiểm soát không?**

Sơ đồ triage:

~~~mermaid
flowchart TD
    A["Ghi nhận lỗi và endpoint"] --> B["Kiểm tra status.maven.org"]
    B --> C{"Component có incident?"}
    C -->|Có| D["Theo dõi incident, giữ deployment/log"]
    C -->|Không| E["Kiểm tra HTTP status và request"]
    E --> F{"Portal publishing hay Central download?"}
    F -->|Portal/API| G["Kiểm tra token, namespace, deployment, upload size"]
    F -->|Download| H["Kiểm tra mạng, proxy, egress, cache và rate limit"]
    G --> I["Kiểm tra Usage Center nếu là publishing limit"]
    H --> J["Phân biệt 403, 404, 429 và 5xx"]
    I --> K["Thu thập bằng chứng và liên hệ đúng kênh"]
    J --> K
    D --> K
~~~

Nếu status page báo tất cả operational, vẫn cần tiếp tục điều tra. Trạng thái xanh không kiểm tra được proxy, firewall, DNS, NAT, quyền tài khoản hoặc cấu hình build ở phía tổ chức.

## 4. Kiểm tra kết nối và thu thập thông tin kỹ thuật

Nên thử một URL artifact đã biết tồn tại để tách vấn đề kết nối khỏi lỗi GAV. Ví dụ POM Apache Maven:

~~~text
https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9.pom
~~~

### Linux/macOS

~~~bash
curl -sS -o /dev/null -w \
  "http=%{http_code} connect=%{time_connect}s first_byte=%{time_starttransfer}s total=%{time_total}s bytes=%{size_download}\n" \
  -I https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9.pom

curl -IL https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9.pom

nslookup repo.maven.apache.org
traceroute repo.maven.apache.org
~~~

### Windows PowerShell

~~~powershell
curl.exe -sS -o NUL -w "http=%{http_code} connect=%{time_connect}s first_byte=%{time_starttransfer}s total=%{time_total}s bytes=%{size_download}" -I https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9.pom

curl.exe -IL https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9.pom

nslookup repo.maven.apache.org
tracert repo.maven.apache.org
~~~

Ghi lại timestamp, HTTP status, thời gian kết nối, redirect, DNS result và môi trường chạy. Nếu chỉ một runner lỗi, so sánh kết quả với máy khác có cùng GAV nhưng egress khác. Nếu nhiều hệ thống cùng lỗi, kiểm tra proxy/NAT/VPN hoặc incident của nhà cung cấp.

Không đưa toàn bộ output debug chưa lọc vào ticket công khai. Log Maven/Gradle có thể chứa URL nội bộ, username, token hoặc thông tin môi trường; hãy che dữ liệu nhạy cảm trước khi chia sẻ.

## 5. Phân biệt các mã lỗi thường gặp

| Mã/kết quả | Ngữ cảnh thường gặp | Hướng điều tra |
| --- | --- | --- |
| `401 Unauthorized` | Portal API hoặc Portal session | Token hết hạn/sai, header không đúng, credentials chưa được cấp |
| `403 Forbidden` | Publisher API/namespace hoặc download từ Central | Kiểm tra quyền namespace khi publish; với download, kiểm tra policy block/abuse và egress IP |
| `404 Not Found` | GAV/path sai, file chưa được publish hoặc URL classifier sai | Kiểm tra groupId/artifactId/version, repository path, trạng thái deployment và độ trễ index |
| `429 Too Many Requests` | Download/consume từ Maven Central hoặc API có giới hạn | Xem loại endpoint và usage pattern; giảm traffic, cache và tránh retry dồn dập |
| `5xx` | Server, CDN, gateway hoặc dịch vụ trung gian | Kiểm tra status page, request timestamp và thử lại có backoff khi phù hợp |
| Timeout/DNS/TLS | Mạng nội bộ, proxy, DNS, firewall, chứng thư hoặc dịch vụ | Kiểm tra curl, DNS, route, proxy và trust store |
| `413` hoặc lỗi upload dung lượng | Archive upload vượt giới hạn hoặc proxy giới hạn body | Kiểm tra kích thước bundle và giới hạn proxy; Portal upload hiện hỗ trợ archive tối đa 1 GB |

**Không gộp mọi lỗi 403 thành một nguyên nhân.** Khi publish, 403 có thể là thiếu quyền với namespace hoặc xác thực; khi tải từ Maven Central, 403 có thể báo traffic bị chặn theo Terms of Service hoặc cơ chế chống lạm dụng. Đọc nội dung response và endpoint trước khi kết luận.

HTTP 429 và 403 trên đường download cũng khác nhau: 429 là tín hiệu rate limit tạm thời; 403 có thể là policy enforcement nghiêm trọng hơn. Không thử xoay IP, giả User-Agent hoặc vượt proxy để né block. https://central.sonatype.org/faq/403-error-central/

## 6. Kiểm tra deployment khi upload/publish gặp vấn đề

Với Central Publisher Portal, upload, validation và publish là các bước riêng. Sau upload thành công, lưu deployment ID và theo dõi trạng thái:

| State | Ý nghĩa | Việc cần làm |
| --- | --- | --- |
| `PENDING` | Đang chờ validation service | Chờ và truy vấn lại |
| `VALIDATING` | Portal đang kiểm tra bundle | Chờ, đọc kết quả sau khi hoàn tất |
| `VALIDATED` | Bundle đạt validation | Nếu `USER_MANAGED`, chờ người có quyền Publish |
| `PUBLISHING` | Đang đồng bộ lên Maven Central | Theo dõi cùng deployment ID |
| `PUBLISHED` | Đã publish thành công | Kiểm tra consumer/download |
| `FAILED` | Deployment có lỗi | Lưu errors và bằng chứng trước khi sửa |

Có thể xem deployment trong tab Deployments của Portal hoặc gọi Publisher API:

~~~bash
curl --request POST \
  --header "Authorization: Bearer ${CENTRAL_TOKEN}" \
  "https://central.sonatype.com/api/v1/publisher/status?id=${DEPLOYMENT_ID}"
~~~

Ví dụ trên giả định token và deployment ID đã được đưa vào biến môi trường an toàn; không ghi giá trị secret vào command history hoặc log. Response status có deployment ID, deployment name, state, PURL và errors khi có.

Nếu deployment FAILED và cần Sonatype hỗ trợ, **không drop deployment trước khi lưu bằng chứng hoặc trước khi được hướng dẫn**. Các file gắn với deployment có thể hữu ích cho quá trình điều tra. Nếu Portal không tạo deployment ID, kiểm tra archive, kích thước và cấu trúc trước khi upload lại.

## 7. Giới hạn kích thước archive upload

Central Publisher Portal hiện hỗ trợ archive tối đa **1 GB cho mỗi lần upload**. Archive phải giải nén được và tuân theo Maven Repository Layout. Một archive có thể chứa nhiều component, nhưng mỗi request upload chỉ gửi một archive.

Trước upload:

~~~bash
ls -lh central-bundle.zip
unzip -t central-bundle.zip
unzip -l central-bundle.zip
~~~

PowerShell:

~~~powershell
Get-Item -LiteralPath "central-bundle.zip" | Select-Object Name, Length
tar -tf central-bundle.zip
~~~

Nếu bundle vượt 1 GB:

- Kiểm tra archive có chứa file build thừa, backup, test report hoặc binary không định phát hành không.
- Bỏ file duplicate hoặc alternate archive không có giá trị với consumer.
- Tối ưu tài nguyên lớn không cần thiết trong JAR/Javadoc.
- Tách các release độc lập thành các deployment phù hợp, không phá vỡ quan hệ version hoặc yêu cầu đồng bộ giữa module.

Không bỏ POM, chữ ký, checksum, sources hoặc Javadoc bắt buộc chỉ để giảm dung lượng. Nếu archive nhỏ hơn giới hạn và giải nén hợp lệ nhưng vẫn upload lỗi, lưu log/screenshot/các bước tái hiện và liên hệ Central Support. https://central.sonatype.org/publish/publish-portal-upload/

## 8. Publishing limits: theo dõi file count, release size và release count

Publishing limits là giới hạn về **hoạt động phát hành** của tổ chức. Chúng khác với rate limit download. Sonatype hiện theo dõi ba metric theo organization:

| Metric | Đo lường | Ví dụ nguyên nhân tăng |
| --- | --- | --- |
| File count | Tổng số file được publish trong tháng | Nhiều classifier, module, platform variant, file generated hoặc file trùng |
| Release size | Tổng dung lượng các file được publish trong tháng | JAR lớn, native binary, tài nguyên tĩnh hoặc archive tài liệu |
| Release count | Số sự kiện release trong tháng | Publish từng thay đổi nhỏ hoặc release tự động quá thường xuyên |

Các metric được cộng gộp ở cấp organization và có thể bao gồm nhiều namespace. Chúng được đánh giá theo tháng dương lịch hiện tại, không phải trung bình nhiều tháng. Một release lớn hoặc một đợt security fix vẫn được tính đầy đủ vào tháng đó.

### Usage Center là nguồn ngưỡng hiện hành

Đăng nhập Central Publisher Portal rồi mở `Publishing → Usage Center`:

`https://central.sonatype.com/publishing/usage`

Usage Center hiển thị:

- Số liệu tổng hợp của organization trong tháng hiện tại.
- File count, release size và release count.
- Trạng thái trong hạn, sắp chạm hoặc mức cảnh báo nghiêm trọng.
- Dữ liệu chi tiết theo namespace nếu quyền của người dùng cho phép.
- Xu hướng ba tháng và khả năng export dữ liệu CSV.

Các thẻ metric có chỉ báo màu: vàng từ khoảng 75% để cảnh báo sắp chạm năng lực, đỏ từ 90% để báo mức nghiêm trọng. Ngưỡng thực tế của organization được hiển thị ngay trong Usage Center và có thể thay đổi theo chính sách của Sonatype. Không dùng một bảng số liệu percentile trong tài liệu hướng dẫn để suy ra quota áp dụng cho tài khoản của mình. https://central.sonatype.org/publish/publish-portal-usage-center/

### Cách theo dõi định kỳ

1. Chọn đúng organization ở Usage Center.
2. Ghi lại file count, release size và release count đầu kỳ/cuối kỳ.
3. Mở bảng namespace để xác định project nào tạo phần lớn usage.
4. Xem xu hướng ba tháng để phân biệt đợt tăng đột biến với mức tăng liên tục.
5. Export CSV nếu cần đối chiếu với CI release history.
6. Nếu namespace được gộp sai organization hoặc dữ liệu bất thường, liên hệ Central Support kèm organization, namespace và mô tả sai lệch.

Không chỉ nhìn metric tổng. Một namespace có thể là nguồn phát sinh file count lớn, trong khi namespace khác tạo release size lớn; cách xử lý sẽ khác nhau.

## 9. Grace period và điều kiện enforcement

Khi organization vượt một ngưỡng publishing trong tháng, Sonatype áp dụng **grace period 30 ngày** thay vì chặn ngay lập tức. Khoảng grace period này nhằm tạo thời gian để nhóm kiểm tra usage, giảm số file/dung lượng/tần suất hoặc yêu cầu mức cao hơn.

Các nguyên tắc vận hành:

- Grace period được kích hoạt khi vượt một ngưỡng trong tháng.
- Nếu grace period kết thúc mà organization vẫn vượt metric tương ứng, các release mới khiến metric đó tiếp tục vượt ngưỡng có thể bị từ chối.
- Enforcement áp dụng cho metric và phạm vi bị vượt (organization hoặc namespace), không mặc định là khóa toàn bộ mọi hoạt động của organization.
- Artifact đã publish trước đó vẫn có thể được tải; giới hạn publishing không xóa release cũ.
- Grace period được reset sau **hai tháng liên tiếp** nằm dưới các ngưỡng; lần vượt tiếp theo có thể bắt đầu một grace period mới.

Nếu dự kiến một release lớn hoặc security fix có thể làm vượt ngưỡng, liên hệ Sonatype trước khi publish thay vì đợi đến lúc pipeline bị chặn. Các trường hợp cần gia hạn grace period được xem xét theo từng tình huống. https://central.sonatype.org/publish/maven-central-publishing-limits/

## 10. Phân biệt community open source và company/commercial publishing

Publishing volume và tính chất thương mại là hai yếu tố độc lập.

Theo chính sách hiện hành của Sonatype, từ **01-10-2026**, nếu bất kỳ artifact nào được publish có tính chất thương mại — nghĩa là hỗ trợ việc áp dụng, tích hợp hoặc vận hành sản phẩm/dịch vụ thương mại của tổ chức — tổ chức cần Maven Central Publisher Pro, bất kể file count, release size hay release count có nằm trong ngưỡng miễn phí hay không.

Các ví dụ có thể thuộc phạm vi commercial publishing:

- SDK và generated client gắn với sản phẩm thương mại.
- Driver, agent, integration hoặc platform component phân phối cho khách hàng.
- Developer tool hoặc build tooling nằm trong mô hình phân phối thương mại.
- Thư viện được dùng để triển khai, tích hợp hoặc vận hành dịch vụ thương mại.

Một dự án mã nguồn mở được công ty tài trợ không tự động bị xem là commercial. Cần đánh giá liệu artifact có tham gia go-to-market, adoption, integration hoặc operation của sản phẩm/dịch vụ thương mại hay thực sự là community open-source project độc lập.

Nếu organization có cả artifact thương mại và một số artifact cộng đồng độc lập, có thể yêu cầu miễn trừ theo artifact hoặc groupId cho phần community open source đủ điều kiện. Chuẩn bị:

- Organization và namespace/groupId cụ thể.
- Mô tả dự án và mục đích phân phối.
- Vì sao artifact không thuộc commercial go-to-market.
- Xác nhận artifact thương mại khác trong organization (nếu có).

Không suy luận chỉ từ số liệu Usage Center rằng organization đủ điều kiện dùng miễn phí. Hãy phân loại nội dung phát hành theo chính sách và kiểm tra hướng dẫn Publisher Pro hiện hành. https://central.sonatype.org/publish/maven-central-publishing-limits/

## 11. Giảm publishing usage mà vẫn giữ release có ích

Khi Usage Center báo sắp chạm ngưỡng, xác định metric gây tăng trước khi thay đổi build.

### Giảm file count

- Chỉ publish artifact và classifier mà consumer cần.
- Kiểm tra có tạo nhiều archive khác định dạng nhưng nội dung giống nhau không.
- Loại bỏ backup, test fixture, report nội bộ và file generated không dành cho distribution.
- Kiểm tra multi-module build có vô tình publish aggregator hoặc artifact nội bộ không cần công khai không.
- Không tạo thêm artifact cho mỗi build snapshot hoặc mỗi commit nếu không phải release cần phân phối.

POM, chữ ký, checksum, sources JAR và Javadoc JAR là các file thường gặp trong release chuẩn. Tập trung loại bỏ file bổ sung không có giá trị thay vì bỏ metadata và file cần thiết cho consumer.

### Giảm release size

- Loại bỏ resource lớn không cần thiết khỏi JAR.
- Tránh đóng gói hình ảnh, font, media hoặc binary tĩnh không thuộc chức năng thư viện.
- Giữ sources/Javadoc tập trung vào nội dung cần phân phối.
- Kiểm tra Javadoc archive có chứa tài nguyên dư thừa không.
- Đánh giá native binary và platform variants để đảm bảo từng file thực sự cần thiết.

### Giảm release count

- Publish release-ready version thay vì mọi build trung gian.
- Gộp thay đổi nhỏ vào cùng một release khi phù hợp với versioning và lịch phát hành.
- Tránh phát hành version mới chỉ vì một thay đổi tài liệu hoặc metadata nhỏ nếu không cần thiết.
- Tách CI verification khỏi publishing: build/test ở mọi commit, publish ở tag/release đã duyệt.

Không thay đổi API hoặc bỏ artifact consumer đang dùng chỉ để giảm usage mà không có kế hoạch tương thích. Mọi tối ưu phải giữ nguyên hợp đồng phân phối của thư viện. https://central.sonatype.org/publish/reducing-publishing-usage/

## 12. Consumption limits: xử lý HTTP 429 khi tải dependency

Consumption rate limits là cơ chế riêng với publishing limits. Chúng áp dụng cho lưu lượng mà Maven Central nhìn thấy tại network edge, thường được tổng hợp theo egress IP hoặc đường ra mạng. Lưu lượng có thể đến từ:

- Developer workstation.
- Nhiều runner CI.
- Dependency scanner, SCA tool hoặc SBOM generator.
- Container build và provisioning script.
- Repository manager bị bypass.
- Nhiều team/tenant dùng chung NAT, VPN hoặc hosted CI egress.

Vì vậy, một build đơn lẻ có thể có traffic hợp lý nhưng vẫn nhận 429 nếu tổng traffic qua egress của tổ chức quá cao.

### 429 có nghĩa gì?

HTTP 429 báo rằng lưu lượng tiêu thụ đã vượt một ngưỡng. Sonatype triển khai enforcement theo từng giai đoạn, tập trung trước vào nhóm consumer có traffic cao. Không có một con số request/giây cố định công khai có thể dùng làm quota chung cho mọi tổ chức; hãy theo dõi thông báo và hướng dẫn 429 hiện hành.

Các block ban đầu thường ngắn để báo hiệu cần điều tra. Nếu cùng pattern overconsumption tiếp tục lặp lại, block có thể kéo dài hơn, tối đa tới 30 ngày trong trường hợp tái diễn/sustained. Retry dồn dập thường làm tình hình tệ hơn.

### Cách xử lý 429

1. Ghi lại endpoint bị 429: repository download, Search hay Publisher Portal.
2. Xác định egress IP/IP range mà Maven Central nhìn thấy.
3. Kiểm tra NAT gateway, corporate proxy, VPN, hosted CI và shared runners.
4. Liệt kê build, scanner, container job và tool đang tải trực tiếp từ Central.
5. Kiểm tra repository manager cache có được sử dụng thật hay một số job đang bypass.
6. Giảm tải trùng lặp, bật cache và giới hạn số job resolve đồng thời.
7. Dừng retry liên tục; dùng retry có giới hạn và backoff khi cần kiểm tra lại.

Không thay IP, xoay proxy, giả User-Agent hoặc tìm cách né cơ chế enforcement. Nếu traffic bị block, cần điều tra và giảm nguyên nhân gốc. https://central.sonatype.org/faq/429-error/

## 13. Repository manager, shared egress và Maven Central index

### Dùng repository manager để cache dependency

Repository manager như Sonatype Nexus Repository hoặc JFrog Artifactory có thể proxy Maven Central và cache artifact. Thay vì mỗi developer/runner tải cùng một JAR từ internet, lần tải đầu lấy từ Central, các lần sau được phục vụ từ cache nội bộ.

Kiểm tra:

- Maven `settings.xml` có mirror trỏ tới repository manager không.
- Gradle repository block có dùng đúng proxy/mirror không.
- Container build có kế thừa cấu hình repository manager không.
- SCA/SBOM scanner có dùng proxy hay tự tải trực tiếp không.
- Các job ephemeral có tái sử dụng cache hoặc proxy không.

Chỉ cài repository manager là chưa đủ; cần phát hiện traffic bypass. Một số scanner, plugin hoặc script có thể gọi thẳng `repo.maven.apache.org`.

### Shared egress

Nếu nhiều tổ chức/tenant dùng chung egress IP, Maven Central có thể nhìn thấy tổng traffic như một consumer lớn. Khi đó, làm việc với provider hoặc đội network sở hữu NAT/CI/VPN thường hiệu quả hơn việc chỉ điều chỉnh một project.

### Maven Central index

Full Lucene index của Maven Central có thể có kích thước khoảng 400–600 MB nén và được cập nhật theo chu kỳ xấp xỉ hai tuần. Không cấu hình IDE hoặc tool tải full index ở mỗi lần startup/build.

- Cache index tại máy hoặc repository manager.
- Dùng incremental chunks sau lần tải đầy đủ đầu tiên.
- Theo dõi chunk number cao nhất đã áp dụng.
- Chỉ tải lại full index khi local index quá cũ để cập nhật incremental.

Index không phải feed thời gian thực. Artifact mới publish có thể chưa xuất hiện trong index cho đến lần rebuild tiếp theo. https://central.sonatype.org/faq/429-maven-index/

### Artifact runtime/operational

Maven Central được thiết kế chủ yếu cho dependency build-time có thể cache, không phải CDN để hàng trăm máy tải lại server distribution hoặc runtime tarball trong mỗi lần deploy/khởi động.

Với file runtime lớn:

- Dùng kênh phân phối chính thức của dự án như GitHub Releases, CDN hoặc object storage.
- Nếu phải lấy từ Maven Central, cache file trong artifact store/repository manager của tổ chức.
- Phân phối nội bộ từ cache thay vì để mỗi node truy cập Central.

## 14. Retry, backoff và bảo toàn trạng thái

Không dùng cùng một chính sách retry cho mọi lỗi:

| Lỗi | Hành vi phù hợp |
| --- | --- |
| 429 từ Central download | Giảm tải, kiểm tra egress/cache; retry giới hạn với backoff, tôn trọng `Retry-After` nếu response có |
| 5xx tạm thời | Retry giới hạn với exponential backoff và jitter; ghi request/time |
| 401/403 do token/quyền | Không retry mù; kiểm tra credential, namespace và policy |
| 404 do GAV/path | Xác minh tọa độ và trạng thái publish trước khi retry |
| Timeout sau upload | Kiểm tra Portal/deployment history trước khi gửi upload mới |
| Portal `PUBLISHING` | Giữ deployment ID và poll status; không upload lại |
| Archive vượt 1 GB hoặc ZIP lỗi | Sửa bundle trước khi gửi lại |

Ví dụ chiến lược retry download:

~~~text
attempt 1 -> wait 2s + jitter
attempt 2 -> wait 4s + jitter
attempt 3 -> wait 8s + jitter
then stop and escalate
~~~

Các khoảng chờ trên chỉ là ví dụ nội bộ, không phải thời gian retry do Sonatype quy định. Dùng giới hạn phù hợp với pipeline và không lặp vô hạn.

Với upload, lưu deployment ID ngay khi nhận response. Nếu request timeout trước khi biết kết quả, kiểm tra Portal theo deployment name, GAV và thời điểm trước khi gửi lại để tránh tạo deployment trùng. Với deployment FAILED cần hỗ trợ, giữ lại deployment để Sonatype có thể điều tra.

## 15. Status page và thông báo incident

Đưa status check vào runbook on-call:

1. Mở `https://status.maven.org/`.
2. Kiểm tra CDN nếu consumer không tải được dependency.
3. Kiểm tra Portal nếu đăng nhập, upload hoặc publish thất bại.
4. Kiểm tra Search nếu kết quả tìm kiếm không cập nhật.
5. Xem Past Incidents và thời gian ảnh hưởng.
6. Đăng ký email/Slack/Atom/RSS nếu nhóm cần nhận cảnh báo tự động.

Nếu status page có incident:

- Ghi incident title, component và timestamp.
- Liên kết incident với CI run và deployment ID bị ảnh hưởng.
- Tạm dừng retry dồn dập.
- Giữ log và trạng thái deployment.
- Chỉ resume sau khi incident được cập nhật/resolved và kiểm tra lại một request mẫu.

Nếu status page không có incident, tiếp tục kiểm tra network path, proxy, DNS, token, namespace, quota và cấu hình client. https://central.sonatype.org/pages/support/

## 16. Chuẩn bị thông tin trước khi liên hệ hỗ trợ

Một yêu cầu hỗ trợ có thể được xử lý nhanh hơn nếu người nhận có đủ dữ liệu để xác định endpoint, thời điểm, phạm vi và cách tái hiện. Trước khi gửi, hãy chuẩn bị:

| Nhóm | Thông tin cần có |
| --- | --- |
| Tóm tắt | Một câu mô tả lỗi, ví dụ upload bundle bị timeout hoặc download trả 429 |
| Ảnh hưởng | Một project hay nhiều project; CI bị dừng hay developer chỉ bị chậm; có release/security fix bị chặn không |
| Thời gian | Timestamp kèm múi giờ, thời điểm bắt đầu và tần suất xảy ra |
| Dịch vụ | Portal, Publisher API, CDN/download, Search hay Usage Center |
| Endpoint | URL/hostname và HTTP method; không gửi URL chứa token hoặc query secret |
| HTTP | Status code, response body/header đã loại bỏ dữ liệu nhạy cảm |
| Publisher | Namespace, GAV/PURL, deployment name và deployment ID |
| Bundle | Kích thước, định dạng archive, kết quả test extract, checksum |
| Môi trường | Maven/Gradle version, JDK, OS, CI provider, cloud/region |
| Network | Egress IP/IP range, NAT/proxy/VPN và repository manager nếu có |
| Tái hiện | Các bước tối thiểu, lệnh đã chạy và kết quả |
| Đã thử | Status page, retry/backoff, cache, proxy, mirror hoặc thay đổi cấu hình đã kiểm tra |

### Bổ sung riêng cho HTTP 429

Với 429 từ Maven Central, egress IP hoặc IP range là thông tin đầu tiên Sonatype cần để tra cứu. Central nhìn traffic ở network edge nên không thể xác định chỉ bằng tên organization, project hoặc tài khoản.

Gửi kèm:

- Egress IP/IP range của NAT gateway, proxy, VPN hoặc hosted CI.
- Endpoint cụ thể: `repo1.maven.org`, `repo.maven.apache.org`, `search.maven.org` hay `central.sonatype.com`.
- Traffic đến từ Maven/Gradle builds, CI jobs, scanners, SCA tools, container builds, provisioning hay scripts.
- Có repository manager không; traffic nào đang đi qua manager và traffic nào bypass.
- Toolchain, CI platform, cloud provider và orchestration environment.
- Điều tra đã thực hiện, thay đổi đã áp dụng và kết quả.

Nếu egress thuộc shared platform và bạn không thể xác định IP, nói rõ điều đó, cung cấp provider/platform và nhờ đội sở hữu shared egress phối hợp. Đừng tự đoán một IP công khai.

### Bổ sung riêng cho upload/publish

- Kiểm tra archive nhỏ hơn 1 GB.
- Kiểm tra archive có giải nén được.
- Lưu deployment ID nếu Portal đã tạo.
- Lưu nguyên văn validation errors hoặc response body đã làm sạch.
- Ghi deployment state cuối cùng và thời điểm quan sát.
- Nếu yêu cầu điều tra deployment FAILED, giữ deployment lại; không drop trước khi được hướng dẫn.

### Khi release đã publish nhưng chưa xuất hiện trong Search

Kiểm tra trước:

1. Portal state có thực sự là PUBLISHED không?
2. File POM/JAR có tải trực tiếp được từ repository CDN theo đúng GAV không?
3. Đã qua khoảng thời gian đồng bộ/lập chỉ mục chưa?

Tài liệu hỗ trợ Sonatype đề nghị liên hệ Central Support nếu artifact đã release nhưng kết quả không xuất hiện trên Central sau **4 giờ**, hoặc có inconsistency. Đừng dùng riêng Search làm bằng chứng rằng binary đã hoặc chưa được publish. https://central.sonatype.org/pages/support/

## 17. Kênh liên hệ hỗ trợ phù hợp

### Central Support cho publisher

Với đăng ký publisher, lỗi publishing, validation, kết quả Search hoặc yêu cầu thêm/bớt publisher user cho namespace, tài liệu Central hướng dẫn liên hệ:

`central-support@sonatype.com`

Nếu organization có commercial Sonatype support account, dùng kênh support theo hợp đồng; các ticket thương mại được định tuyến riêng. Với 429, đọc hướng dẫn rate-limit và cung cấp egress IP trước khi gửi yêu cầu.

### Vấn đề tiêu thụ artifact

Nếu lỗi download xảy ra trong mạng doanh nghiệp:

- Làm việc với đội network/proxy/firewall để xác minh outbound route.
- Nếu traffic qua repository manager, kiểm tra remote proxy, cache, upstream URL và request logs.
- Nếu dùng shared CI/cloud egress, làm việc với provider hoặc đội quản trị nền tảng.
- Sau khi đã kiểm tra các lớp này, liên hệ Central Support với dữ liệu kỹ thuật đã thu thập.

### Hệ thống yêu cầu cũ

Không dùng hướng dẫn cũ yêu cầu mở ticket tại `issues.sonatype.org`. Sonatype đã ngừng hệ thống này và thay bằng Central Support qua email/Zendesk. Kiểm tra tài liệu hỗ trợ hiện hành trước khi theo một bài hướng dẫn OSSRH cũ. https://central.sonatype.org/faq/what-happened-to-issues-sonatype-org/

## 18. Mẫu yêu cầu hỗ trợ

Mẫu sau giúp tập hợp thông tin trước khi gửi. Chọn đúng một vấn đề chính cho mỗi yêu cầu; các vấn đề không liên quan nên tách riêng.

~~~text
Subject: [Maven Central] <mô tả ngắn lỗi>

Issue summary:
<Một câu mô tả lỗi và endpoint>

Impact:
<Số project/team/runner bị ảnh hưởng; release nào đang bị chặn>

First observed:
<YYYY-MM-DD HH:MM:SS + timezone>

Service / endpoint:
<Central CDN / Publisher Portal / Publisher API / Search>
<Hostname + path, không có token hoặc secret>

HTTP status / error:
<Status code, response message đã loại bỏ thông tin nhạy cảm>

Publisher details (nếu liên quan):
Organization:
Namespace:
GAV/PURL:
Deployment name:
Deployment ID:
Deployment state:

Bundle details (nếu upload):
Archive format:
Archive size:
SHA-256:
Archive extraction test:

Environment:
Build tool and version:
JDK:
Operating system:
CI/cloud provider and region:
Repository manager:
Proxy/NAT/VPN:
Egress IP or range:

Reproduction:
1. <Bước 1>
2. <Bước 2>
3. <Bước 3>

Diagnostics:
<curl status/timing, DNS, traceroute, relevant sanitized logs>

What we checked:
<Status page, Usage Center, cache, proxy, retry, endpoint>

What changed:
<Điều chỉnh đã thử và kết quả>

Attachments:
<Screenshot, log đã làm sạch, CSV usage hoặc archive metadata>
~~~

Đây là bản nháp nội bộ. Chỉ gửi dữ liệu cần thiết cho vấn đề đang điều tra; không đính kèm toàn bộ repository hoặc build workspace nếu chưa được yêu cầu.

## 19. Bảo vệ credentials và dữ liệu vận hành

Central Support không cần password, publishing token hoặc PGP private key để điều tra. Tài liệu Sonatype nói rõ support sẽ không yêu cầu những thông tin này; nếu người dùng gửi, credential có thể bị xem là đã compromise và token có thể bị revoke.

Trước khi gửi log hoặc screenshot:

- Xóa header `Authorization` và giá trị Bearer token.
- Che username/password trong Maven `settings.xml` và Gradle properties.
- Không gửi PGP private key, passphrase hoặc file chứa secret.
- Che biến môi trường, URL có query token, cookie và session identifier.
- Xem lại log Maven `-X`/Gradle `--debug` vì chúng có thể in cấu hình và thông tin xác thực.
- Giữ lại timestamp, endpoint, status code, deployment ID và phần error cần thiết.

Nếu token hoặc password đã lộ trong ticket/log/chat, coi credential đó là compromised: revoke/rotate theo quy trình của tổ chức, tạo token mới và rà soát log truy cập. Không chờ support yêu cầu mới xử lý.

## 20. Runbook xử lý sự cố theo thứ tự

Khi có incident liên quan Maven Central, người trực vận hành có thể dùng trình tự sau:

1. **Ghi nhận:** timestamp, người báo, project, endpoint, thao tác và ảnh hưởng.
2. **Phân loại:** download, Portal/API, Search hay Usage Center; ghi HTTP status.
3. **Kiểm tra status:** xem component tương ứng trên status page và incident history.
4. **Kiểm tra deployment:** nếu upload đã tạo ID, lưu ID và truy vấn state; không upload lại mù.
5. **Kiểm tra quota:** mở Usage Center nếu publishing; xác định metric, organization và namespace.
6. **Kiểm tra network/egress:** nếu download 429/403 hoặc timeout, xác định NAT/proxy/VPN, cache và traffic bypass.
7. **Giảm tác động:** dừng retry vô hạn, bật cache hoặc tạm hoãn job không thiết yếu; không né enforcement.
8. **Giữ bằng chứng:** logs đã làm sạch, response, deployment ID, archive checksum, egress IP và reproduction steps.
9. **Escalate:** dùng Central Support hoặc commercial support đúng kênh.
10. **Khôi phục:** sau khi xử lý nguyên nhân, chạy một request/build mẫu và xác nhận trạng thái deployment/consumer.
11. **Đóng incident:** ghi root cause, phạm vi, hành động khắc phục và thay đổi runbook/monitoring.

Không kết thúc incident chỉ vì một lần retry thành công. Xác nhận traffic pattern, cache hoặc cấu hình gây lỗi đã được xử lý để tránh tái diễn.

## 21. Bài tập tự kiểm tra

**Câu 1.** Maven Central status page báo operational nhưng runner CI không tải được dependency. Nên kiểm tra gì tiếp?

*Đáp án:* DNS, proxy, firewall, NAT/egress, TLS, repository manager và endpoint từ chính runner gặp lỗi.

**Câu 2.** Publishing limits gồm những metric nào?

*Đáp án:* File count, release size và release count theo organization trong tháng hiện tại.

**Câu 3.** Nguồn nào hiển thị ngưỡng publishing hiện hành của organization?

*Đáp án:* Usage Center trong Central Publisher Portal; ngưỡng có thể thay đổi nên không suy ra từ số liệu percentile chung.

**Câu 4.** Vượt ngưỡng publishing có làm artifact đã publish bị xóa không?

*Đáp án:* Không. Enforcement ảnh hưởng release mới theo metric/phạm vi bị vượt; artifact đã publish vẫn có thể được tải.

**Câu 5.** Từ ngày 01-10-2026, artifact có tính chất thương mại cần điều kiện gì?

*Đáp án:* Maven Central Publisher Pro, độc lập với publishing volume; cần phân loại artifact theo mục đích thương mại và kiểm tra chính sách hiện hành.

**Câu 6.** HTTP 429 khi tải dependency có giống publishing limit không?

*Đáp án:* Không. 429 là consumption rate limit theo traffic mà Central nhìn thấy ở network edge; publishing limit theo file count, release size và release count.

**Câu 7.** Khi bị 429, có nên xoay IP hoặc retry liên tục không?

*Đáp án:* Không. Cần tìm traffic source, egress path, cache bypass và giảm lưu lượng; retry dồn dập hoặc né block có thể làm tình hình nghiêm trọng hơn.

**Câu 8.** Archive upload có giới hạn kích thước bao nhiêu?

*Đáp án:* Tối đa 1 GB cho mỗi archive upload theo tài liệu Portal hiện hành.

**Câu 9.** Nếu release FAILED và cần Sonatype hỗ trợ, có nên drop deployment trước không?

*Đáp án:* Không. Giữ deployment và các file liên quan để hỗ trợ điều tra; chỉ drop khi không cần bằng chứng hoặc theo hướng dẫn phù hợp.

**Câu 10.** Những thông tin nào đặc biệt quan trọng khi gửi yêu cầu hỗ trợ 429?

*Đáp án:* Egress IP/IP range, endpoint, nguồn tạo traffic, repository manager/cache, toolchain/CI/cloud và điều tra đã thực hiện.

## 22. Tài liệu tham khảo chính thức

- Maven Central Status: https://status.maven.org/
- Sonatype — Advanced Guide for Checking Central Repository Status: https://central.sonatype.org/central-status/
- Sonatype — Maven Central Publishing Limits: https://central.sonatype.org/publish/maven-central-publishing-limits/
- Sonatype — Usage Center: https://central.sonatype.org/publish/publish-portal-usage-center/
- Sonatype — Reducing Publishing Usage: https://central.sonatype.org/publish/reducing-publishing-usage/
- Sonatype — Uploading a Deployment Bundle: https://central.sonatype.org/publish/publish-portal-upload/
- Sonatype — 429 Too Many Requests and Maven Central Consumption Limits: https://central.sonatype.org/faq/429-error/
- Sonatype — 429 Contact Support: https://central.sonatype.org/faq/429-contact-support/
- Sonatype — 429 Maven Central Index Download Limits: https://central.sonatype.org/faq/429-maven-index/
- Sonatype — 403 Forbidden error downloading from Central: https://central.sonatype.org/faq/403-error-central/
- Sonatype — Where to Find Help: https://central.sonatype.org/pages/support/
- Sonatype — What Happened to issues.sonatype.org?: https://central.sonatype.org/faq/what-happened-to-issues-sonatype-org/

**Điều cần ghi nhớ:** Xác định đúng endpoint và HTTP status trước khi xử lý. Theo dõi publishing usage trong Usage Center; phân biệt publishing limits, consumption rate limits và giới hạn archive 1 GB. Khi cần hỗ trợ, gửi deployment ID, egress IP, timestamp, response và bước tái hiện đã làm sạch; tuyệt đối không gửi password, publishing token hoặc PGP private key.
