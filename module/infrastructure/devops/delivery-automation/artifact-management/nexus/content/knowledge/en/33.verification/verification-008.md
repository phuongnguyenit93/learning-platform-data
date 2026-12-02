# Kiểm tra cleanup với dữ liệu đại diện trước khi dùng thực tế

Cleanup policy trong Sonatype Nexus Repository giúp loại bỏ component và asset không còn cần thiết khỏi repository, kiểm soát tốc độ tăng dung lượng và giảm lượng dữ liệu phải quản lý. Tuy nhiên, một policy có thể xóa nhầm dependency đang dùng, phiên bản cần rollback hoặc Docker image vẫn được triển khai ở một môi trường khác. Việc tạo policy và thấy cấu hình hợp lệ trong giao diện chưa chứng minh rằng kết quả xóa phù hợp với nhu cầu của tổ chức.

Trước khi áp dụng cleanup vào repository đang phục vụ build và phát hành, cần thử nghiệm bằng tập dữ liệu đại diện cho cách nhóm thực sự publish, download, giữ phiên bản và triển khai artifact. Bài này trình bày cách tạo dữ liệu thử, xác định trước mục tiêu giữ/xóa, chạy cleanup có kiểm soát, đo tác động lên metadata và blob storage, rồi xác minh bằng chính các client Maven, npm và Docker.

Sau bài học, người học có thể:

- Chuyển yêu cầu lưu giữ artifact thành bộ tiêu chí cleanup có thể kiểm chứng.
- Tạo dữ liệu đại diện với nhiều tuổi đời, lịch sử download, loại phiên bản và kích thước.
- Ghi nhận inventory trước và sau cleanup bằng giao diện và REST API.
- Kiểm tra policy trên repository thử nghiệm, phân tích kết quả và phát hiện xóa nhầm.
- Phân biệt xóa component với thu hồi dung lượng vật lý trong blob store.
- Đặt tiêu chí go/no-go và triển khai policy theo từng repository trong production.

## 1. Cleanup cần được kiểm chứng ở những lớp nào?

Một lần cleanup có ít nhất ba kết quả khác nhau cần xác nhận:

1. **Kết quả policy:** component nào được chọn để xóa theo tiêu chí và repository được gắn policy.
2. **Kết quả repository:** component/asset nào còn truy vấn được sau khi task chạy; client có còn tải được artifact cần giữ không.
3. **Kết quả lưu trữ:** dung lượng blob store thực tế có được thu hồi hay không sau bước compaction phù hợp.

Cleanup policy áp dụng lên repository có nội dung, chẳng hạn hosted hoặc proxy repository tùy định dạng và phiên bản. Group repository là điểm truy cập tổng hợp; nó không phải nơi lưu bản sao nội dung độc lập để cleanup. Nếu client lấy artifact qua group, phải xác định thành viên hosted/proxy nào thực sự chứa component và kiểm tra kết quả ở cả repository thành viên lẫn group endpoint.

```mermaid
flowchart TD
  A[Chốt yêu cầu lưu giữ] --> B[Tạo repository pilot và dữ liệu đại diện]
  B --> C[Ghi inventory và checksum trước cleanup]
  C --> D[Tạo policy và gắn vào repository pilot]
  D --> E[Chạy task Cleanup repositories]
  E --> F{Kết quả giữ/xóa đúng kỳ vọng?}
  F -->|Không| G[Dừng rollout, phân tích policy và dữ liệu]
  F -->|Có| H[Kiểm tra client và build/deploy]
  H --> I[Chạy Compact blob store nếu được hỗ trợ]
  I --> J[Đo dung lượng, lưu bằng chứng và phê duyệt]
```

Không nên dùng riêng số lượng component hoặc dung lượng đĩa làm bằng chứng thành công. Policy có thể xóa đúng component nhưng chưa giải phóng dung lượng vật lý; ngược lại, dung lượng đĩa giảm không chứng minh các artifact quan trọng vẫn còn nguyên.

## 2. Xác định yêu cầu lưu giữ trước khi tạo policy

Trước khi cấu hình, hỏi chủ sở hữu repository những artifact nào cần tồn tại và vì sao. Một số câu hỏi cần có câu trả lời rõ:

- Artifact nào đang được build, deploy hoặc chạy trong production?
- Cần giữ bao nhiêu ngày lịch sử để rollback hoặc tái tạo build?
- Release đã phát hành có thời hạn lưu giữ khác snapshot, prerelease hoặc build thử nghiệm không?
- Artifact nào phải được giữ theo yêu cầu audit, hợp đồng hoặc chính sách bảo mật?
- Có dependency nào cần sẵn sàng trong thời gian upstream ngừng hoạt động hoặc khi build ngoại tuyến không?
- Những repository nào là nguồn có thẩm quyền (hosted), repository nào chỉ cache upstream (proxy)?
- Ai chịu trách nhiệm xác nhận ngoại lệ và xử lý yêu cầu phục hồi?

Hãy chuyển câu trả lời thành ma trận lưu giữ thay vì chỉ ghi một con số TTL chung cho toàn Nexus.

| Nhóm dữ liệu | Ví dụ | Quy tắc lưu giữ cần chốt |
|---|---|---|
| Release production | Maven release, package npm đã phát hành, image Docker đang chạy | Giữ theo thời hạn rollback, hỗ trợ và audit; xác định rõ các version được bảo vệ |
| Release cũ | Version đã thay thế nhưng còn có thể cần rollback | Giữ tối thiểu số ngày hoặc số phiên bản đã được chủ dịch vụ phê duyệt |
| Snapshot/prerelease | Maven SNAPSHOT, package preview, image build từ nhánh feature | Có thể cleanup nhanh hơn khi đã xác định không còn pipeline phụ thuộc |
| Build tạm thời | Artifact từ pull request, branch thử nghiệm, CI job ngắn hạn | Gắn quy ước tên/version và thời hạn ngắn; xác minh không trùng namespace release |
| Dependency proxy cache | Package public đã tải qua proxy | Cho phép tái tải nếu upstream sẵn sàng; giữ lâu hơn nếu cần phục vụ build khi upstream gián đoạn |
| Artifact có yêu cầu đặc biệt | Bản phát hành cần điều tra sự cố, audit hoặc hỗ trợ khách hàng | Quản lý trong repository hoặc quy trình lưu trữ có chủ sở hữu và ngoại lệ rõ ràng |

Cleanup policy là công cụ tự động hóa quyết định đã thống nhất. Nó không tự hiểu artifact nào đang được triển khai trong production, artifact nào là bản rollback cuối cùng hoặc artifact nào bị ràng buộc bởi hợp đồng. Nếu có ngoại lệ, hãy biểu diễn bằng repository riêng, quy ước đặt tên/phiên bản hoặc policy được kiểm thử riêng; không dựa vào một giả định chưa được chứng minh về cách regex hay điều kiện policy kết hợp.

## 3. Chuẩn bị môi trường pilot an toàn

### 3.1. Dùng repository thử nghiệm độc lập

Tạo repository pilot trong một Nexus staging hoặc môi trường kiểm thử có cùng phiên bản, định dạng repository, loại blob store và cấu hình gần production. Dùng blob store riêng nếu có thể để số liệu dung lượng không bị lẫn với dữ liệu thật. Đặt tên dễ nhận biết, ví dụ:

- `cleanup-pilot-maven-hosted`
- `cleanup-pilot-npm-hosted`
- `cleanup-pilot-docker-hosted`
- `cleanup-pilot-maven-proxy`

Không gắn policy thử nghiệm vào repository production để “xem thử nó xóa gì”. Cleanup là thao tác thay đổi dữ liệu; sau khi component bị xóa và blob store được compact, khả năng phục hồi có thể phụ thuộc backup hoặc khả năng publish/tải lại artifact.

Nếu phải dùng staging được khôi phục từ production, trước tiên xác nhận staging có database và blob store tách biệt. Không để staging vô tình dùng chung blob store hoặc database với production. Kiểm tra hostname, credential, outbound network và quyền ghi để pipeline thử nghiệm không thể publish vào repository thật.

### 3.2. Chọn dữ liệu có tính đại diện

Tập dữ liệu pilot cần đại diện cho cả quy mô và hình dạng dữ liệu production. Chỉ tạo vài component nhỏ không đủ để phát hiện tác động đến metadata Maven, Docker layer dùng chung hoặc thời gian chạy task.

Với từng format, tạo các nhóm dữ liệu:

- Component mới tạo, component cũ nhưng vừa được download, component cũ không được download trong thời gian dài.
- Nhiều version của cùng component/package/image, gồm version được giữ, version đủ điều kiện xóa và version nằm sát ngưỡng tuổi.
- Artifact có nhiều asset, classifier hoặc metadata đi kèm.
- Artifact lớn và nhỏ, dữ liệu trùng layer/blob hoặc nhiều tag tham chiếu đến nội dung Docker có thể dùng chung.
- Tên component/asset có ký tự đặc biệt, scope, namespace hoặc tag theo quy ước thực tế.
- Artifact được client truy cập qua group repository cũng như truy cập trực tiếp repository thành viên.

Tạo dữ liệu bằng chính quy trình publish mà nhóm sử dụng: Maven deploy, npm publish và Docker push. Điều này giúp giữ đúng cấu trúc metadata và quan hệ giữa component với asset. Có thể bổ sung dữ liệu tổng hợp để tăng quy mô, nhưng không nên tự tạo file trong blob store hoặc sửa database trực tiếp.

### 3.3. Ma trận dữ liệu thử

Trước khi upload, lập bảng dự kiến từng trường hợp. Ví dụ:

| ID kiểm thử | Artifact | Tuổi dữ liệu | Lịch sử truy cập | Kỳ vọng |
|---|---|---:|---|---|
| M-01 | Maven `org.example:service-api:4.2.0` | Mới | Download hôm nay | Giữ |
| M-02 | Maven `org.example:service-api:3.8.0` | Cũ | Download gần đây | Giữ theo ngoại lệ rollback |
| M-03 | Maven `org.example:service-api:2.1.0-SNAPSHOT` | Cũ | Không download trong thời gian thử | Xóa nếu policy snapshot cho phép |
| M-04 | Maven component thử nghiệm đã quá ngưỡng tuổi | Rất cũ | Không download | Xóa |
| N-01 | npm `@example/ui-kit@5.1.0` | Mới | Download hôm nay | Giữ |
| N-02 | npm `@example/ui-kit@2.0.0` | Cũ | Không download | Xóa nếu không nằm trong release được bảo vệ |
| D-01 | Docker `payments:stable` | Mới | Pull hôm nay | Giữ |
| D-02 | Docker `payments:rollback-2025` | Cũ | Không pull gần đây | Giữ theo ngoại lệ rollback |
| D-03 | Docker tag build thử nghiệm hết hạn | Cũ | Không pull | Xóa theo policy đã xác nhận |
| P-01 | Dependency public qua proxy | Đã cache | Download gần đây | Giữ theo cache policy |
| P-02 | Dependency public qua proxy | Đã cache lâu | Không download | Có thể xóa và tải lại nếu upstream còn sẵn sàng |

Các tuổi dữ liệu trong bảng chỉ là nhãn để thiết kế test. Khi thực hiện, dùng timestamp và ngưỡng thực tế theo policy; tạo dữ liệu ở hai phía của ngưỡng và ít nhất một trường hợp sát ngưỡng để phát hiện sai lệch về đơn vị ngày, múi giờ hoặc thời điểm task chạy.

## 4. Tạo dữ liệu đại diện cho Maven, npm và Docker

### 4.1. Maven

Publish nhiều version của cùng một tọa độ Maven vào hosted repository pilot. Cần có POM, JAR và nếu hệ thống dùng thì cả classifier như `sources`/`javadoc`. Tạo cả release và snapshot theo version policy được hỗ trợ. Tải một số version qua group/proxy endpoint để Nexus ghi nhận lịch sử sử dụng, sau đó để một số version không được truy cập.

Ví dụ lệnh publish bằng Maven:

```bash
mvn deploy \
  -DaltDeploymentRepository=cleanup-pilot::default::https://nexus.example.net/repository/cleanup-pilot-maven-hosted/
```

Lệnh trên chỉ minh họa endpoint; cấu hình thực tế cần có `distributionManagement` hoặc `altDeploymentRepository` phù hợp với phiên bản Maven và credential được lưu an toàn trong `settings.xml`. Không truyền password trực tiếp trên command line hoặc commit credential vào source control.

Kiểm tra sau khi publish:

- POM và binary có cùng tọa độ và version.
- Metadata Maven phản ánh các version được publish.
- Download một số version qua endpoint mà client production sẽ dùng.
- Ghi nhận version được giữ do rollback dù không có lượt download gần đây.

Không chỉ kiểm tra một JAR. Cleanup một component có thể ảnh hưởng nhiều asset thuộc component đó; xác nhận policy tác động đúng component và không để lại metadata tham chiếu đến asset đã xóa.

### 4.2. npm

Publish package thử nghiệm với nhiều version, gồm package có scope và package không scope nếu production sử dụng cả hai. Tải một số version qua registry group để tạo lịch sử truy cập. Kiểm tra cả metadata package và tarball.

Ví dụ:

```bash
npm publish --registry=https://nexus.example.net/repository/cleanup-pilot-npm-hosted/
npm view @example/ui-kit versions --registry=https://nexus.example.net/repository/npm-pilot-group/
npm pack @example/ui-kit@5.1.0 --registry=https://nexus.example.net/repository/npm-pilot-group/
```

Các lệnh cần chạy trong thư mục package có `package.json` hợp lệ và credential npm được cấu hình trong `.npmrc` hoặc secret store. `npm view` và `npm pack` giúp kiểm tra metadata và tải tarball theo đường client sẽ sử dụng.

Đưa vào bộ test một version cũ nhưng cần giữ để rollback, một version cũ đủ điều kiện cleanup và một version mới. Xác nhận metadata sau cleanup không còn quảng bá version đã xóa và các version được giữ vẫn tải được. Với package scope, kiểm tra path encoded slash qua reverse proxy nếu kiến trúc production có sử dụng lớp này.

### 4.3. Docker

Push image có nhiều tag và nhiều layer, gồm tag hiện hành, tag rollback và tag build tạm. Nếu có thể, tạo hai tag cùng trỏ đến một image digest để kiểm tra quan hệ tag/manifest; cũng tạo một image khác có layer riêng. Pull một số tag qua registry endpoint của Nexus và ghi nhận digest.

Ví dụ:

```bash
docker tag payments:4.2.0 nexus.example.net:18444/cleanup-pilot/payments:stable
docker push nexus.example.net:18444/cleanup-pilot/payments:stable

docker tag payments:4.2.0 nexus.example.net:18444/cleanup-pilot/payments:rollback-2025
docker push nexus.example.net:18444/cleanup-pilot/payments:rollback-2025

docker pull nexus.example.net:18444/cleanup-pilot/payments:stable
```

Thay hostname, port và đường dẫn theo chiến lược Docker connector/reverse proxy thực tế. Ghi lại digest trước cleanup bằng `docker inspect` hoặc `docker manifest inspect` tùy loại image và client. Kiểm tra mọi kiến trúc nếu dùng multi-platform image.

Docker cần được kiểm thử riêng vì tag, manifest và layer có quan hệ tham chiếu. Xóa một tag không có nghĩa mọi layer riêng của image lập tức được thu hồi; một layer có thể còn được tag hoặc manifest khác tham chiếu. Xác minh bằng digest và pull thực tế, không chỉ dựa vào số tag hiển thị trong giao diện.

## 5. Ghi inventory trước khi chạy cleanup

Tạo baseline đủ để so sánh trước/sau. Lưu thời điểm, repository name, policy dự kiến, số component, số asset, dung lượng theo báo cáo của Nexus/blob store, và danh sách artifact được giữ hoặc dự kiến xóa.

Nexus Repository REST API có thể hỗ trợ inventory. Ví dụ liệt kê component trong repository:

```bash
curl -sS -u "$NEXUS_USER:$NEXUS_TOKEN" \
  "https://nexus.example.net/service/rest/v1/components?repository=cleanup-pilot-maven-hosted"
```

Response có thể được phân trang bằng `continuationToken`; phải lấy hết các trang trước khi kết luận số lượng hoặc danh sách đầy đủ. Dùng API reference của phiên bản đang chạy để xác nhận schema và tham số. Tránh in credential hoặc response có thông tin nội bộ nhạy cảm ra log dùng chung.

Với inventory lớn, lưu các trường cần thiết như repository, component id, group/name/version, asset path, checksum, last modified và kích thước nếu API cung cấp. REST API có thể trả dữ liệu component/asset khác nhau theo định dạng; không giả định mọi trường có mặt cho tất cả repository.

Ví dụ lấy danh sách asset:

```bash
curl -sS -u "$NEXUS_USER:$NEXUS_TOKEN" \
  "https://nexus.example.net/service/rest/v1/assets?repository=cleanup-pilot-maven-hosted"
```

Ghi nhận checksum cho các artifact quan trọng. Sau cleanup, so sánh checksum và thực hiện download lại từ Nexus. Nếu artifact còn hiện trong component search nhưng asset không tải được, đó là lỗi cần dừng rollout và điều tra.

Đối với Docker, bổ sung digest của manifest và các layer cần thiết. Đối với Maven, lưu cả POM, JAR và metadata; đối với npm, lưu metadata version và tarball. Baseline phải thể hiện cả các artifact cố ý không tải gần đây nhưng được giữ theo yêu cầu rollback/audit.

## 6. Tạo policy và dự đoán kết quả

Trong Nexus Repository, mở phần **Administration → Repository → Cleanup Policies** (tên/đường dẫn menu có thể khác theo phiên bản), tạo policy theo repository format và chọn tiêu chí được phiên bản đó hỗ trợ. Sau đó gắn policy vào đúng repository pilot.

Các tiêu chí thường gặp gồm tuổi component, thời điểm download gần nhất, tên component hoặc asset theo regex, và tiêu chí đặc thù cho một số định dạng như Docker. Tên trường, đơn vị, điều kiện hỗ trợ và cách kết hợp nhiều tiêu chí có thể thay đổi theo định dạng và phiên bản Nexus; hãy kiểm tra giao diện/API reference của chính môi trường đang chạy.

Trước khi chạy task, viết bảng dự đoán từng component:

| Component | Tiêu chí policy có thể khớp | Kỳ vọng | Lý do |
|---|---|---|---|
| `service-api:4.2.0` | Mới hoặc vừa download | Giữ | Đang dùng trong release hiện hành |
| `service-api:3.8.0` | Cũ, không download gần đây | Giữ | Version rollback được bảo vệ |
| `service-api:2.1.0-SNAPSHOT` | Cũ và không download | Xóa | Snapshot thử nghiệm hết hạn |
| `ui-kit@5.1.0` | Mới, có download | Giữ | Version npm đang dùng |
| `ui-kit@2.0.0` | Cũ, không download | Xóa | Không còn pipeline phụ thuộc |
| `payments:stable` | Tag hiện hành | Giữ | Image production |
| `payments:rollback-2025` | Cũ, ít download | Giữ | Bản rollback được chủ dịch vụ xác nhận |
| `payments:pr-1842` | Tag build tạm, quá hạn | Xóa | Build tạm đã hết vòng đời |

Nếu giao diện của phiên bản đang dùng có chức năng preview/policy evaluation, dùng chức năng đó để kiểm tra trước và lưu kết quả. Nếu không có preview được hỗ trợ, không tự suy diễn từ tên policy; hãy dùng staging pilot và baseline inventory làm bằng chứng thực thi. Đừng dùng thử policy bằng cách gắn vào repository production rồi quan sát kết quả sau khi xóa.

### 6.1. Kiểm tra logic kết hợp tiêu chí

Khi policy có nhiều tiêu chí, xác định điều kiện được kết hợp theo logic của Nexus version/format hiện hành. Đừng mặc định rằng “component cũ VÀ chưa download gần đây” hay “component cũ HOẶC chưa download gần đây” nếu chưa kiểm chứng. Tạo dữ liệu chỉ khớp tiêu chí A, chỉ khớp tiêu chí B, khớp cả A và B, và không khớp tiêu chí nào. Chạy pilot rồi đối chiếu kết quả với ma trận dự đoán.

Với regex, kiểm tra:

- Regex áp dụng lên tên component hay asset path.
- Chuỗi được so khớp toàn phần hay một phần.
- Quy tắc escape, chữ hoa/thường và ký tự đặc biệt.
- Namespace/scope/group path có bị bỏ sót không.
- Một pattern có vô tình khớp release được bảo vệ không.

Không dùng một regex rộng để cleanup mọi định dạng trước khi đã thử với tên đại diện. Nếu cần bảo vệ artifact quan trọng, nên thiết kế repository riêng hoặc cơ chế giữ ngoại lệ dễ kiểm tra, thay vì dựa vào negative lookahead hay cú pháp regex chưa được xác nhận trong UI.

### 6.2. Kiểm tra thời gian và lịch sử download

Tạo component nằm trước, sau và đúng sát ngưỡng tuổi. Download một số component ngay trước lần chạy cleanup để xác nhận tiêu chí last downloaded hoạt động theo dữ liệu của repository. Không chỉ dựa vào timestamp của máy build hoặc thời gian publish trong CI; policy dùng dữ liệu Nexus ghi nhận.

Nếu định dùng tiêu chí last downloaded, kiểm tra xem mọi client/format có tạo lịch sử download như kỳ vọng hay không. Artifact có thể được sử dụng qua một proxy khác, cache trung gian hoặc mirror ngoài Nexus, nên số liệu Nexus không nhất thiết phản ánh toàn bộ nhu cầu của tổ chức. Với dữ liệu chưa có lịch sử download, xác nhận cách phiên bản Nexus xử lý trường hợp đó bằng một test riêng.

## 7. Chạy cleanup task có kiểm soát

Cleanup policy không tự chạy chỉ vì đã được tạo và gắn vào repository. Cần thực thi task cleanup tương ứng hoặc lịch đã được cấu hình. Task phổ biến trong Nexus Repository 3 là **Admin - Cleanup repositories using their associated policies**. Tên task có thể thay đổi theo phiên bản.

Quy trình pilot:

1. Kiểm tra repository pilot chỉ chứa dữ liệu thử nghiệm và policy được gắn đúng repository.
2. Chụp baseline inventory và xác nhận backup/khả năng dựng lại dữ liệu thử.
3. Kiểm tra task không chạy đồng thời với thao tác bảo trì khác có thể làm sai kết quả đo.
4. Chạy cleanup task thủ công trên staging/pilot hoặc lịch thử nghiệm đã kiểm soát.
5. Theo dõi trạng thái task, thời gian chạy, log và lỗi theo repository.
6. Sau khi task kết thúc, lấy inventory mới và so sánh với bảng dự đoán.
7. Chỉ tiếp tục nếu component giữ/xóa đúng kỳ vọng và client kiểm tra đạt yêu cầu.

Không đánh giá task chỉ bằng trạng thái “Success”. Task có thể hoàn thành nhưng policy đã chọn sai dữ liệu. Ngược lại, một số component có thể không bị xóa do tiêu chí chưa đạt, dữ liệu đang được tham chiếu hoặc lỗi theo định dạng; hãy kiểm tra log và inventory để giải thích từng trường hợp.

### 7.1. Đối chiếu sau cleanup

Với từng ID kiểm thử, ghi lại:

- Component có còn xuất hiện trong component search không?
- Các asset con có còn tải được không?
- Metadata theo định dạng có phản ánh đúng các version còn lại không?
- Artifact giữ lại có checksum giống baseline không?
- Artifact dự kiến xóa có còn truy cập được qua group endpoint hoặc cache client không?
- Có lỗi trong log task, log Nexus hoặc log client không?

Một artifact đã bị xóa khỏi repository có thể vẫn còn trong cache phía client, local Maven repository, npm cache hoặc Docker daemon. Vì vậy, phép thử cần dùng một client sạch hoặc xóa cache client trong môi trường pilot có kiểm soát trước khi kiểm tra tải qua Nexus. Nếu chỉ chạy build trên máy đã cache dependency, build có thể thành công dù Nexus đã xóa artifact cần thiết.

## 8. Kiểm tra thu hồi dung lượng blob store

Sau khi cleanup xóa component, dung lượng vật lý có thể chưa giảm ngay. Nexus tách việc loại bỏ component/asset khỏi repository với việc thu hồi blob không còn được tham chiếu. Trong các blob store có hỗ trợ, task **Admin - Compact blob store** được dùng để thu hồi phần dung lượng đã trở thành không còn sử dụng sau cleanup.

Trình tự cần giữ:

1. Chờ cleanup task hoàn tất và kiểm tra inventory repository.
2. Chọn đúng blob store liên quan đến repository pilot.
3. Xác nhận loại blob store và phiên bản hỗ trợ compaction theo tài liệu Sonatype.
4. Chạy Compact blob store theo cửa sổ bảo trì phù hợp; theo dõi log, thời gian và lỗi.
5. Đo lại dung lượng theo cả số liệu Nexus và hệ thống lưu trữ bên dưới.

Không phải mọi backend lưu trữ đều có cách reclaim giống nhau. Với object storage hoặc dịch vụ cloud, cần kiểm tra khả năng hỗ trợ của Nexus version, delete marker, lifecycle, versioning và chi phí lưu trữ của nhà cung cấp. Không xóa thủ công object hoặc file trong blob store để “dọn nhanh”; thao tác ngoài Nexus có thể làm database và blob store mất nhất quán.

Nếu số component giảm nhưng dung lượng không giảm, kiểm tra task compaction, blob store được chọn, blob còn được component khác tham chiếu, layer Docker dùng chung, bản lưu trữ/versioning ở backend và độ trễ cập nhật metric. Không chạy lặp compaction liên tục mà chưa xác định nguyên nhân.

## 9. Kiểm thử chức năng sau cleanup bằng client thật

Chạy test qua endpoint mà developer và CI/CD thực sự sử dụng, thường là group repository hoặc Docker registry endpoint. Kiểm tra cả artifact được giữ và artifact dự kiến xóa.

| Client | Kiểm tra artifact giữ lại | Kiểm tra artifact đã cleanup |
|---|---|---|
| Maven | Resolve POM/JAR, classifier và version được giữ; xác minh checksum | Từ local repository sạch, thử resolve version đã xóa và xác nhận không còn được Nexus phục vụ |
| npm | `npm view`, `npm pack` hoặc `npm install` version được giữ | Từ cache sạch, truy vấn/tải version đã xóa; kiểm tra packument không còn quảng bá version đó |
| Docker | Pull tag/digest được giữ trên daemon sạch; xác minh digest | Pull tag đã xóa và kiểm tra manifest/layer không còn được phục vụ như trước |
| REST API | Tìm component/asset và xác nhận metadata còn đúng | Kiểm tra component/asset đã chọn xóa không còn trong inventory của repository |

Ví dụ test Maven:

```bash
mvn -U dependency:get \
  -Dartifact=org.example:service-api:4.2.0 \
  -DremoteRepositories=https://nexus.example.net/repository/maven-pilot-group/
```

Ví dụ test npm:

```bash
npm view @example/ui-kit@5.1.0 version \
  --registry=https://nexus.example.net/repository/npm-pilot-group/
npm pack @example/ui-kit@5.1.0 \
  --registry=https://nexus.example.net/repository/npm-pilot-group/
```

Ví dụ test Docker:

```bash
docker pull nexus.example.net:18444/cleanup-pilot/payments:stable
docker image inspect nexus.example.net:18444/cleanup-pilot/payments:stable
```

Các lệnh trên chỉ là ví dụ. Dùng tọa độ, registry, credential và endpoint đúng của môi trường pilot. Khi kiểm tra artifact dự kiến xóa, kết quả có thể là 404 hoặc “not found” tùy định dạng; điều quan trọng là artifact không còn được phân phối từ repository đã cleanup và không ảnh hưởng version được giữ.

## 10. Tiêu chí go/no-go

Chỉ xem policy đạt yêu cầu khi mọi điều kiện bắt buộc sau được chứng minh:

| Tiêu chí | GO khi | NO-GO khi |
|---|---|---|
| Đúng phạm vi | Policy chỉ gắn vào repository dự kiến; không ảnh hưởng repository khác | Sai repository, group member hoặc format |
| Đúng component | Tất cả artifact dự kiến xóa đã được chọn; tất cả artifact được bảo vệ còn tồn tại | Có artifact production/rollback/audit bị xóa hoặc artifact hết hạn vẫn còn do policy không hoạt động |
| Metadata | Maven/npm/Docker metadata nhất quán với component/asset còn lại | Version list, tag hoặc metadata trỏ đến nội dung không còn khả dụng |
| Client | Build, publish và deploy đại diện chạy đúng qua endpoint thực tế | Build phụ thuộc artifact bị xóa; client cache che giấu lỗi; publish bị ảnh hưởng |
| Blob store | Compaction hoàn tất nếu backend hỗ trợ; số liệu dung lượng có thể giải thích | Blob store lỗi, dung lượng không rõ nguyên nhân hoặc có thao tác xóa thủ công ngoài Nexus |
| Vận hành | Task log, thời gian chạy, người sở hữu và lịch chạy đã được ghi lại | Task lỗi, thời gian chạy vượt cửa sổ hoặc không có cảnh báo/owner |
| Phục hồi | Có backup/restore hoặc nguồn republish được kiểm thử và đạt RPO/RTO | Không thể khôi phục artifact quan trọng sau khi cleanup/compaction |

Một lần pilot thành công chưa đủ nếu bộ dữ liệu quá nhỏ hoặc không đại diện. Nếu production có hàng triệu component, nhiều Docker layer lớn hoặc lịch sử download phân bố không đồng đều, phải thử với quy mô và phân bố gần thực tế để đo thời gian task, tải database, I/O và tác động lên client.

## 11. Triển khai production theo từng bước

Sau khi pilot đạt GO, rollout từng repository thay vì bật một policy tổng quát trên toàn hệ thống:

1. Chọn repository ít rủi ro và có owner xác nhận trước.
2. Sao lưu database và blob store theo quy trình nhất quán của phiên bản Nexus; xác nhận có thể restore hoặc republish.
3. Ghi inventory và dung lượng baseline của repository/blob store.
4. Tạo policy có tên thể hiện format, mục tiêu và ngưỡng lưu giữ; ghi lại lý do từng tiêu chí.
5. Gắn policy vào một repository, chạy task thủ công trong cửa sổ ít tải và theo dõi.
6. Đối chiếu inventory, kiểm tra client và chạy compaction nếu phù hợp.
7. Đánh giá kết quả với owner rồi mới chuyển repository tiếp theo.
8. Chỉ lập lịch tự động sau khi có vài chu kỳ chạy thành công và có cảnh báo khi task lỗi hoặc thời gian chạy bất thường.

Không triển khai cleanup đồng thời với đợt release lớn, di chuyển blob store hoặc nâng cấp Nexus nếu chưa đánh giá tương tác. Khi task cleanup đang chạy, theo dõi CPU, heap, database connection, I/O và thời gian phản hồi repository. Nếu ảnh hưởng đến build, dừng lịch chạy tiếp theo và điều tra trước khi mở rộng.

### 11.1. Rollback và phục hồi

Tắt lịch cleanup hoặc bỏ gắn policy sẽ ngăn những lần cleanup tiếp theo; thao tác này không tự khôi phục component đã xóa. Nếu cleanup chọn nhầm dữ liệu:

- Dừng các lần chạy tiếp theo và giữ log/task history.
- Xác định component/asset bị ảnh hưởng từ baseline inventory.
- Nếu blob chưa bị thu hồi và có quy trình phục hồi được Sonatype hỗ trợ, làm theo hướng dẫn đúng phiên bản.
- Nếu đã compact hoặc dữ liệu không còn, restore database và blob store theo một điểm khôi phục nhất quán, hoặc republish/refetch từ nguồn có thẩm quyền.
- Kiểm tra checksum, metadata và các client trước khi mở lại pipeline.
- Sửa policy, tái tạo bộ test gây lỗi và chỉ triển khai lại sau khi pilot đạt GO.

Không restore riêng database hoặc riêng blob store theo cách tùy ý; hai phần có tham chiếu lẫn nhau. Với proxy repository, artifact có thể tải lại từ upstream nếu remote còn sẵn sàng và quyền truy cập cho phép. Với hosted repository, cần nguồn publish/backup khác nếu artifact đã bị xóa vật lý.

## 12. Những lỗi kiểm thử thường gặp

1. **Dùng quá ít dữ liệu.** Bộ test không có version cũ, component sát ngưỡng, artifact lớn hoặc nhiều asset nên không phản ánh production.
2. **Không tạo lịch sử download.** Policy dựa vào last downloaded nhưng toàn bộ dữ liệu test chưa từng được tải, khiến kết quả không đại diện.
3. **Chỉ kiểm tra giao diện.** Component còn hiển thị không chứng minh asset có thể tải; component biến mất cũng chưa cho biết blob store đã thu hồi dung lượng.
4. **Bỏ qua group repository.** Cleanup chạy trên repository thành viên nhưng client truy cập group; metadata tổng hợp có thể cần kiểm tra riêng.
5. **Không kiểm tra client cache.** Build vẫn thành công từ cache cục bộ dù Nexus đã xóa artifact.
6. **Hiểu sai regex hoặc cách kết hợp tiêu chí.** Policy chọn quá rộng hoặc không chọn component dự kiến.
7. **Coi tag Docker là một blob độc lập.** Layer có thể dùng chung giữa nhiều manifest/tag; cần kiểm tra digest và tham chiếu thực tế.
8. **Kỳ vọng dung lượng giảm ngay sau cleanup.** Có thể cần task compaction hoặc backend storage xử lý thêm.
9. **Chạy cleanup trên production để xem kết quả.** Không có phép preview an toàn nếu phiên bản không hỗ trợ; staging pilot mới là nơi xác minh.
10. **Không thử restore.** Có backup nhưng chưa từng restore không chứng minh khả năng phục hồi.

## 13. Checklist thực hành

- [ ] Có chủ sở hữu repository và yêu cầu lưu giữ được phê duyệt.
- [ ] Đã xác định artifact production, rollback, audit và dependency cần giữ.
- [ ] Staging/pilot dùng database và blob store tách biệt production.
- [ ] Dữ liệu thử bao phủ format, tuổi, download history, version, asset, tag, digest và kích thước thực tế.
- [ ] Đã tạo ma trận dự kiến giữ/xóa cho từng component.
- [ ] Đã xác nhận logic kết hợp tiêu chí, regex, đơn vị ngày và hành vi dữ liệu chưa có lịch sử download.
- [ ] Đã ghi baseline component, asset, checksum và dung lượng.
- [ ] Đã chạy cleanup task trên repository pilot và đọc log.
- [ ] Đã so sánh inventory sau cleanup với ma trận dự đoán.
- [ ] Đã thử Maven, npm và Docker qua endpoint thực tế bằng client sạch.
- [ ] Đã chạy compact blob store nếu backend/phiên bản hỗ trợ và đo lại dung lượng.
- [ ] Đã thử quy trình restore/republish và xác định người chịu trách nhiệm.
- [ ] Đã có tiêu chí GO/NO-GO, lịch chạy, cảnh báo và kế hoạch rollout từng repository.

## Tài liệu tham khảo

- [Sonatype - Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): tạo policy, tiêu chí và cách áp dụng cho repository.
- [Sonatype - Cleanup Policies: Managing Storage](https://help.sonatype.com/en/cleanup-policies---managing-storage.html): quan hệ giữa cleanup policy, cleanup task và dung lượng lưu trữ.
- [Sonatype - Tasks](https://help.sonatype.com/en/tasks.html): tạo, lập lịch, theo dõi và kiểm tra task trong Nexus Repository.
- [Sonatype - Blob Stores](https://help.sonatype.com/en/blob-stores.html): các loại blob store và lưu trữ nội dung artifact.
- [Sonatype - Compact Blob Store Task](https://help.sonatype.com/en/compact-blob-store-task.html): thu hồi dung lượng blob không còn được tham chiếu trên các backend được hỗ trợ.
- [Sonatype - Components REST API](https://help.sonatype.com/en/components-rest-api.html): liệt kê component và phân trang inventory.
- [Sonatype - Assets REST API](https://help.sonatype.com/en/assets-rest-api.html): liệt kê asset trong repository.
- [Sonatype - Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html): schema và endpoint REST API theo phiên bản.
