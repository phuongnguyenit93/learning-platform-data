# Kiểm tra điều kiện hỗ trợ xuất bản qua group trước khi sử dụng

## 1. Mục tiêu và điều kiện quyết định

Group repository của Nexus thường cung cấp một URL đọc chung cho nhiều repository member. Một câu hỏi thường gặp khi cấu hình CI/CD là liệu có thể dùng cùng URL group để vừa pull vừa publish artifact hay không.

Câu trả lời phụ thuộc vào **format, edition/license, phiên bản, cấu hình writable repository và quyền của tài khoản**. Tài liệu Sonatype hiện hành xác định cơ chế xuất bản qua group cho **Docker và npm** trong các entitlement có license. Quản trị viên chọn một hosted repository làm nơi lưu các request ghi; POST/PUT gửi tới URL group được định tuyến vào hosted repository đã chọn. Đây không phải hành vi mặc định của mọi group. Xem [Deployment to Group Repositories](https://help.sonatype.com/en/nexus-repository-pro-features.html) và [Writable Repository](https://help.sonatype.com/en/configurable-repository-fields.html).

Bài học thuộc chương **Container** của module vận hành Sonatype Nexus Repository. Sau bài này, bạn có thể:

1. Phân biệt luồng đọc group với luồng ghi được định tuyến tới hosted.
2. Xác định format/edition nào hỗ trợ Writable Repository.
3. Kiểm tra entitlement, hosted member, group member và writable target.
4. Cấu hình Docker hoặc npm client publish tới group khi được cấp phép.
5. Hiểu vì sao Maven group không có cùng cơ chế cấu hình này.
6. Kiểm tra authentication/RBAC, connector, reverse proxy và CI secrets.
7. Smoke test, xác minh artifact ở hosted và rollback khi cần.

> **Điểm quyết định:** Không suy ra “group pull được” đồng nghĩa “group nhận publish được”. Chỉ chuyển pipeline sau khi xác minh **format hỗ trợ, license phù hợp, Writable Repository trỏ tới hosted đúng, quyền ghi hợp lệ và request thử nghiệm thành công**.

## 2. Phân biệt luồng đọc và luồng ghi

Một group có hai luồng logic:

- **Luồng đọc:** client GET nội dung qua group. Nexus tìm trong các member theo thứ tự cấu hình và trả nội dung phù hợp.
- **Luồng ghi:** với Docker/npm group trong entitlement hỗ trợ, request POST/PUT tới group được chuyển tới hosted repository đích đã chọn.

~~~mermaid
flowchart TD
  C["Docker hoặc npm client"] --> G["Group endpoint"]
  G --> R{"HTTP method?"}
  R -->|GET / pull / read| M["Tìm nội dung trong group members"]
  M --> H["Hosted member"]
  M --> P["Proxy member"]
  R -->|POST / PUT / publish| W["Writable Repository setting"]
  W --> T["Hosted repository được chọn"]
  T --> S["Lưu component / image"]
  S --> M
~~~

Ví dụ:

~~~text
Group:             docker-all
Group endpoint:    registry.example.org:18445
Hosted member:     docker-hosted
Proxy member:      dockerhub-proxy
Writable target:   docker-hosted
~~~

CI có thể push tới group endpoint nếu tính năng được cấp phép và cấu hình. Nexus định tuyến thao tác ghi tới hosted target. Group không tạo một bản sao lưu trữ độc lập; hosted là nơi lưu artifact, group là endpoint tổng hợp.

| Khái niệm | Chức năng |
|---|---|
| Group members | Xác định nguồn đọc và thứ tự tìm |
| Writable Repository | Chỉ định hosted nhận request ghi từ group |
| Hosted repository | Lưu component/package/image được publish |
| Proxy repository | Cache nội dung từ upstream |
| Client registry URL | Endpoint Docker/npm client gọi |
| Permission | Cho phép user thực hiện thao tác |

## 3. Format và entitlement

Tài liệu Sonatype về Configurable Repository Fields xác định **Writable Repository chỉ có cho group Docker và npm**. Trường này chọn repository để nhận POST/PUT khi client publish tới group URL. Feature matrix Pro liệt kê Deployment to Group Repositories cho Docker và npm trong entitlement có license. Xem [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) và [Nexus Repository Professional Features](https://help.sonatype.com/en/nexus-repository-pro-features.html).

| Format / loại group | Writable Repository theo tài liệu hiện hành? | Cách xuất bản |
|---|---|---|
| Docker group | **Có, trong entitlement được cấp phép** | Chọn hosted target rồi push tới group URL |
| npm group | **Có, trong entitlement được cấp phép** | Chọn hosted target rồi npm publish tới group URL |
| Maven group | **Không có trường Writable Repository này** | Publish trực tiếp tới Maven hosted |
| NuGet group | Không thuộc phạm vi group Docker/npm writable của tính năng này | Publish tới NuGet hosted |
| PyPI group | Không thuộc phạm vi group Docker/npm writable của tính năng này | Publish tới PyPI hosted |
| Format group khác | Không suy rộng từ Docker/npm | Kiểm tra tài liệu format/API trên đúng instance |

Khả năng tạo repository còn phụ thuộc version/edition và format support. Với group publishing, Sonatype ghi rõ phạm vi licensed entitlement. Trước khi triển khai, kiểm tra license/feature matrix của đúng instance.

### 3.1. Kiểm tra entitlement

1. Mở phần quản lý license/entitlement của Nexus instance.
2. Xác định edition/entitlement đang chạy.
3. Đối chiếu mục **Deployment to Group Repositories** trong tài liệu feature matrix.
4. Mở cấu hình group và xác nhận trường **Writable Repository** xuất hiện.
5. Nếu trường không có, publish vào endpoint hosted trực tiếp; không giả lập bằng cách sửa API không được hỗ trợ.

Quyền tạo group không đồng nghĩa license có tính năng ghi qua group. Việc group pull được image cũng không chứng minh group publish đã bật.

## 4. Docker group: cấu hình Writable Repository

### 4.1. Topology

~~~text
docker-all (group)
  Members:
    1. docker-hosted
    2. dockerhub-proxy

  Writable Repository:
    docker-hosted
~~~

Hosted member là nơi lưu image nội bộ; proxy cache image upstream; group cung cấp endpoint tổng hợp. Lựa chọn writable target là cấu hình riêng, không chỉ dựa vào thứ tự member để suy ra nơi ghi.

### 4.2. Cấu hình trong UI

1. Mở **Settings → Repositories**.
2. Chọn Docker group, ví dụ docker-all.
3. Xác minh hosted target tồn tại, online, đúng format và blob store phù hợp.
4. Xác minh hosted là member của group.
5. Ở trường **Writable Repository**, chọn docker-hosted.
6. Lưu cấu hình.
7. Xác minh Docker connector/reverse proxy trỏ đúng group endpoint.
8. Cấp quyền publisher và consumer phù hợp.
9. Push thử image/tag mới, không dùng tag release thật.

Nếu trường Writable Repository không xuất hiện, kiểm tra entitlement, version/edition và loại group. Không mặc định Docker group writable chỉ vì có hosted member.

### 4.3. Docker client publish qua group

Giả sử group được expose qua connector port:

~~~bash
docker login registry.example.org:18445

docker tag billing:1.4.0 \
  registry.example.org:18445/team-a/billing:1.4.0

docker push registry.example.org:18445/team-a/billing:1.4.0
~~~

Port 18445 là connector group trong ví dụ, không phải hosted connector. Docker client nhìn thấy một registry endpoint; Nexus định tuyến thao tác ghi tới docker-hosted đã chọn.

Sau push, kiểm tra hosted repository để xác minh image được lưu đúng target. Sonatype mô tả thao tác push qua group giống quy trình push hosted sau khi chọn Writable Repository. Xem [Pushing Images to a Group Repository](https://help.sonatype.com/en/pushing-images-to-a-group-repository.html).

### 4.4. Tái sử dụng layer và giới hạn Staging

Khi push vào Docker group, Nexus kiểm tra layer đã có trong các member để tránh upload trùng; output có thể hiển thị:

~~~text
Layer already exists
~~~

Điều này giúp tiết kiệm storage và bandwidth. Sonatype cũng lưu ý **không thể dùng Staging moves cho writable repositories là member của Docker group**. Nếu release process phụ thuộc Staging/promote, đánh giá workflow trước khi chuyển sang writable group.

## 5. npm group: cấu hình Writable Repository

### 5.1. Topology

~~~text
npm-all (group)
  Members:
    1. npm-hosted
    2. npm-proxy

  Writable Repository:
    npm-hosted
~~~

npm-hosted nhận package nội bộ. npm-proxy cache package upstream. npm-all cung cấp endpoint đọc chung; khi entitlement hỗ trợ, npm publish gửi tới group URL và package được lưu ở hosted đã chọn. Xem [Publishing npm Packages](https://help.sonatype.com/en/publishing-npm-packages.html).

### 5.2. Cấu hình group

1. Mở Settings → Repositories và chọn npm group.
2. Xác minh hosted/proxy member cùng format npm và đang online.
3. Chọn npm-hosted tại trường **Writable Repository**.
4. Lưu cấu hình và xác minh endpoint group.
5. Kiểm tra user/token có quyền publish qua group tới hosted target.
6. Dùng package scope thử nghiệm để kiểm tra upload và consumer download.

Writable Repository định tuyến POST/PUT tới hosted đã chọn. Request đọc tiếp tục hoạt động theo cấu hình group/member.

### 5.3. Cấu hình client npm

Ví dụ .npmrc dùng group URL:

~~~ini
registry=https://nexus.example.org/repository/npm-all/
//nexus.example.org/repository/npm-all/:_authToken=TOKEN_FROM_CI_SECRET_STORE
always-auth=true
~~~

Đây là mẫu minh họa; auth method/endpoint cần theo Nexus/npm version. Không commit token thật. Dùng secret manager của CI để tạo cấu hình tạm hoặc inject token.

Lệnh publish:

~~~bash
npm publish --registry=https://nexus.example.org/repository/npm-all/
~~~

Có thể đặt publishConfig.registry trong package.json nếu muốn package luôn publish tới registry đó. Sonatype cũng mô tả cách override bằng tham số --registry hoặc publishConfig.

Ví dụ package scope:

~~~json
{
  "name": "@acme/billing-client",
  "version": "0.1.0"
}
~~~

Sau publish, kiểm tra package xuất hiện trong npm-hosted và consumer cài được qua npm-all. Không coi log npm publish thành công là bằng chứng duy nhất; xác minh metadata và tarball ở đúng target.

## 6. Maven group: vì sao phải publish vào hosted?

Maven group cung cấp endpoint resolve chung, thường kết hợp maven-releases, maven-snapshots và proxy Maven Central. Tuy nhiên, Writable Repository theo tài liệu Sonatype chỉ có cho **group Docker và npm**. Vì vậy không cấu hình Maven publish vào group theo cùng mẫu.

~~~text
Download dependency:
  Maven client -> maven-public (group)
  Nexus tìm trong hosted/proxy members

Publish release:
  Maven deploy -> maven-releases (hosted)

Publish snapshot:
  Maven deploy -> maven-snapshots (hosted)
~~~

Ví dụ POM:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.org/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.org/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

Consumer vẫn dùng maven-public trong repositories hoặc Maven mirror. Đường đọc chung không làm Maven group thành write endpoint.

## 7. Đọc và ghi là hai đường xử lý riêng

| Request | Đường xử lý | Kết quả mong đợi |
|---|---|---|
| Docker GET manifest/blob qua group | Group lookup và các member | Đọc hosted/proxy phù hợp |
| Docker POST/PUT qua group | Writable Repository nếu feature bật | Upload vào hosted target |
| npm GET metadata/tarball qua group | Group lookup và các member | Đọc package đã có |
| npm PUT/POST publish qua group | Writable Repository nếu feature bật | Package lưu ở hosted target |
| Maven GET qua group | Group lookup | Đọc hosted/proxy |
| Maven deploy tới group | Không dùng Writable Repository Docker/npm | Dùng Maven hosted URL |
| Push tới proxy | Không phải luồng publish nội bộ | Không dùng proxy làm target |
| Push trực tiếp hosted | Hosted endpoint | Publish theo quyền/deployment policy |

HTTP method là tín hiệu hữu ích, nhưng không thay thế authentication, privilege, repository configuration và policy.

## 8. RBAC và credentials

| Principal | Quyền nên có | Endpoint |
|---|---|---|
| CI publisher Docker | Push tới Docker group khi writable feature bật | Group endpoint |
| CI publisher npm | Publish tới npm group khi writable feature bật | Group endpoint |
| Consumer/developer | Read/pull package/image | Group endpoint |
| Deployment node | Read/pull image/package | Group hoặc hosted |
| Repository administrator | Quản lý group, hosted target, entitlement, role | Nexus UI/API |

Publisher cần privilege phù hợp; không dùng Nexus admin cho CI. Phân biệt 401 do authentication với 403 do permission, entitlement hoặc policy.

Docker login trong CI:

~~~bash
printf '%s' "$NEXUS_DOCKER_PASSWORD" |
  docker login registry.example.org:18445 \
    --username "$NEXUS_DOCKER_USER" --password-stdin
~~~

npm dùng token từ secret manager hoặc auth method phù hợp. Không in nội dung .npmrc có token vào log.

Nguyên tắc:

- Secret chỉ cấp cho trusted release job.
- Tách account read-only và publisher.
- Không đưa token vào image layer, Dockerfile ARG/ENV hoặc artifact.
- Dùng token rotation phù hợp.
- Redact logs và tránh shell trace.
- Không chia sẻ publisher credentials cho pipeline từ fork/branch không tin cậy.

## 9. URL, connector và reverse proxy

Dùng cùng endpoint group cho push/pull có thể giảm số Docker connector ports cần expose. Tuy nhiên, endpoint phải được thiết kế rõ:

- Với connector port, group có port/URL riêng.
- Với reverse proxy/subdomain, hostname phải route tới group connector.
- TLS certificate/SAN khớp hostname Docker client.
- Proxy chuyển tiếp Host/headers và HTTP methods cho upload/download.
- Body size, timeout và buffering đủ cho manifest/layer lớn.
- npm client dùng đúng HTTP(S) path group.

Một số lỗi chỉ xuất hiện khi publish: GET hoạt động nhưng POST/PUT bị block, reverse proxy áp giới hạn body, hoặc auth challenge trả realm URL không truy cập được. Vì vậy **test read và write độc lập**.

## 10. Kiểm thử trước khi đổi pipeline

Không chuyển toàn bộ CI sang group ngay khi UI có trường Writable Repository. Hãy smoke test có kiểm soát.

| Kiểm tra | Điều kiện đạt |
|---|---|
| Entitlement | Feature Deployment to Group Repositories được cấp phép |
| Format | Docker hoặc npm group |
| Hosted target | Hosted cùng format, online, blob store phù hợp |
| Writable setting | Chọn đúng hosted repository |
| Group members | Có member phù hợp cho luồng read |
| Authentication | Client login/token hoạt động qua group |
| Write permission | Publisher được phép POST/PUT |
| Publish smoke test | Artifact mới được lưu ở hosted target |
| Read smoke test | Consumer pull/install qua group thành công |
| Integrity | Digest/integrity phù hợp output |
| Reverse proxy | GET và POST/PUT đi đúng route, không 413/timeout |
| Rollback | Có endpoint hosted trực tiếp dự phòng |

### 10.1. Docker smoke test

~~~bash
docker login registry.example.org:18445
docker tag hello-world:latest \
  registry.example.org:18445/lab/group-write-check:0.1.0
docker push registry.example.org:18445/lab/group-write-check:0.1.0
~~~

Sau push:

1. Mở docker-hosted trong Browse/Search.
2. Tìm path lab/group-write-check và tag 0.1.0.
3. Xác minh manifest/layers ở hosted target.
4. Pull image qua group endpoint.
5. So digest/manifest identity.
6. Thử account read-only để xác minh consumer path.

Nếu output có Layer already exists, đó có thể là hành vi layer reuse; kiểm tra manifest/tag cuối cùng.

### 10.2. npm smoke test

~~~bash
npm publish --registry=https://nexus.example.org/repository/npm-all/
~~~

Sau publish:

1. Kiểm tra metadata package tại npm hosted target.
2. Xác minh version và tarball path.
3. Dùng consumer cài package qua npm group.
4. Xem request logs nếu group read được nhưng publish thất bại.
5. Kiểm tra publishConfig.registry, scope và token đã chọn đúng endpoint.

Không publish version thật đã tồn tại để thử quyền ghi đè.

## 11. Xác minh nơi lưu thực tế

Ghi lại group name/format/endpoint/members, Writable Repository target, trạng thái hosted, blob store, deployment policy, license, roles, connector route và người thay đổi.

Dùng Browse UI hoặc Components/Assets API phù hợp format để tìm asset trong **hosted target**. Với Docker, xác định repository và image/tag/digest. Với npm, xác định package scope/name/version và tarball. Không chỉ kiểm tra group URL vì group không phải nơi lưu độc lập.

Ví dụ phiếu kiểm tra nội bộ:

~~~yaml
publishTest:
  format: docker
  group: docker-all
  endpoint: registry.example.org:18445
  writableRepository: docker-hosted
  artifact: lab/group-write-check:0.1.0
  publisher: ci-container-release
  result: verified
  verification:
    hostedComponentFound: true
    consumerPullThroughGroup: true
    digestMatched: true
~~~

Đây là record nội bộ, không phải Nexus API response. Không ghi token/password/private key. Chỉ đặt result là verified khi có bằng chứng từ Browse/API/log.

## 12. Giới hạn cần đánh giá trước khi dùng writable group

### 12.1. Staging moves với Docker group

Sonatype lưu ý không thể dùng Staging moves cho writable repositories là member của Docker group. Nếu release process phụ thuộc Staging/promote, cần giải quyết yêu cầu này trước khi chuyển sang một endpoint ghi chung. Có thể giữ publish trực tiếp vào hosted nếu staging là bắt buộc. Xem [Pushing Images to a Group Repository](https://help.sonatype.com/en/pushing-images-to-a-group-repository.html).

### 12.2. Cùng endpoint không đồng nghĩa cùng quyền

Một group endpoint duy nhất không có nghĩa mọi user đều có quyền publish. Tách publisher role với consumer role, giới hạn hosted target/path theo tổ chức và giám sát POST/PUT. Nếu không thể biểu đạt quyền mong muốn qua group, dùng URL hosted riêng cho publisher.

### 12.3. Một write target cho mỗi group

Writable Repository chỉ định một repository đích cho thao tác ghi của group. Nếu cần phân loại release/snapshot hoặc image nội bộ/đối tác vào hosted khác nhau, thiết kế group/target riêng phù hợp. Không giả định group tự chọn target theo tag hoặc package scope.

### 12.4. Layer reuse không phải retention

Docker group có thể kiểm tra layer ở member để tránh đẩy trùng. Điều này tiết kiệm storage/bandwidth, nhưng cleanup/retention vẫn phải dựa trên component/tag/manifest và chính sách repository. Không xóa blob thủ công.

### 12.5. Chuyển endpoint ảnh hưởng client và automation

Đổi registry trong .npmrc, Docker host/port hoặc CI variable có thể ảnh hưởng auth, cache, reverse proxy, allowlists và audit. Chuyển đổi theo từng team, ghi endpoint cũ/mới và có phương án rollback.

## 13. Troubleshooting

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra |
|---|---|---|
| Không thấy Writable Repository | Entitlement chưa có hoặc group không phải Docker/npm | License, format/type/version |
| Docker push qua group trả 401 | Token/realm/host sai, login nhầm endpoint | docker login, WWW-Authenticate, TLS/auth logs |
| Docker push trả 403 | Thiếu privilege trên group/target | Nexus RBAC, publisher identity |
| Docker push báo 404/manifest errors | Connector route/group mapping/path sai hoặc hosted target lỗi | Endpoint, reverse proxy, hosted state |
| Docker có Layer already exists | Layer đã có ở member | Xác minh manifest/tag; có thể là tối ưu bình thường |
| Không dùng được Staging moves | Writable hosted là member Docker group | Đánh giá giới hạn feature/release workflow |
| npm publish trả 401 | Token/auth scope hoặc .npmrc sai URL | Registry URL, token realm, scope |
| npm publish trả 403 | Publisher thiếu quyền hoặc entitlement | Role, hosted target, license |
| npm install được nhưng publish không được | Read path hoạt động, write route/permission chưa đúng | Writable target, POST/PUT route, role |
| Publish thành công nhưng hosted không thấy | Sai target/namespace hoặc nhầm group/member | Hosted target, path và API |
| Chỉ hosted URL push được | Group write feature chưa bật hoặc không có license | Writable Repository, entitlement |
| Reverse proxy chỉ cho GET | POST/PUT/body upload bị chặn | Method allowlist, body limit, timeout |
| npm package scope hiển thị sai | package name/scope hoặc metadata sai | package.json, Browse/Search |
| Maven deploy tới group thất bại | Maven group không có writable target trong cơ chế này | distributionManagement trỏ Maven hosted |

### 13.1. Quy trình điều tra

1. Xác nhận client dùng đúng group endpoint.
2. Kiểm tra format: Docker/npm có hỗ trợ writable group theo entitlement không.
3. Kiểm tra license/feature và trường Writable Repository.
4. Xác minh hosted target đúng format, online và có trong group.
5. Kiểm tra auth challenge, token, publisher role và permission.
6. Kiểm tra reverse proxy cho POST/PUT, body size và timeout.
7. Đọc request logs và status cụ thể; phân biệt 401/403/404/413/5xx.
8. Tra Browse/API ở hosted target và so component/package/tag/digest.
9. Nếu chưa khôi phục được, chuyển CI tạm về hosted endpoint trực tiếp và ghi nhận rollback.

## 14. Bài thực hành: chứng minh group có thể nhận publish

### 14.1. Chuẩn bị

- Nexus instance có entitlement Deployment to Group Repositories.
- Docker hosted + Docker group hoặc npm hosted + npm group.
- Hosted target được chọn trong Writable Repository.
- Publisher account và consumer account.
- Endpoint HTTPS qua connector/reverse proxy.
- Artifact/tag/version lab chưa từng publish.

### Bài A — Kiểm tra điều kiện

1. Ghi edition/version và trạng thái license.
2. Xác định format group.
3. Kiểm tra trường Writable Repository có xuất hiện.
4. Chọn hosted target cùng format.
5. Xác nhận publisher có quyền ghi, consumer có quyền đọc.

Kết quả: biết rõ feature được cấp phép và request ghi sẽ tới hosted nào.

### Bài B — Publish Docker qua group

1. Login vào group connector.
2. Tag image lab theo group endpoint.
3. Push image.
4. Quan sát output layer reuse nếu xuất hiện.
5. Tra Docker hosted target và xác minh manifest/tag.
6. Pull qua group và so digest.

### Bài C — Publish npm qua group

1. Cấu hình registry group trong .npmrc hoặc --registry.
2. Chuẩn bị package scope/version lab.
3. Chạy npm publish.
4. Tra package ở npm hosted target.
5. Cài lại package qua npm group bằng consumer read-only.
6. Xác minh metadata/tarball và quyền.

### Bài D — Phân biệt Maven

1. Có Maven group maven-public và hosted maven-releases.
2. Xác nhận không có Writable Repository tương tự Docker/npm group.
3. Publish bằng distributionManagement tới hosted.
4. Resolve dependency qua group.
5. Giải thích vì sao đường đọc chung không biến Maven group thành write endpoint.

### Tiêu chí PASS

| Tiêu chí | Bằng chứng cần có |
|---|---|
| Entitlement | Edition/license cho phép deployment to group |
| Format | Docker hoặc npm group |
| Writable target | Hosted được chọn rõ ràng |
| Authentication | Publisher login qua group thành công |
| Authorization | POST/PUT được phép theo role |
| Storage | Artifact xuất hiện tại hosted target |
| Read path | Consumer tải qua group thành công |
| Integrity | Digest/integrity hoặc manifest/tag đúng |
| Maven distinction | Publish Maven trực tiếp vào hosted |
| Rollback | Có endpoint hosted trực tiếp dự phòng |

## 15. Câu hỏi tự kiểm tra

1. **Mọi group repository đều nhận publish được không?** Không; xét format và entitlement.
2. **Format nào có Writable Repository theo tài liệu Sonatype?** Group Docker và npm.
3. **Writable Repository làm gì?** Định tuyến POST/PUT tới hosted repository đã chọn.
4. **Writable target có thể là proxy không?** Không; target phải là hosted phù hợp.
5. **Docker group push cần gì?** Hosted target được cấu hình làm nơi ghi.
6. **Publish qua group có lưu vào một kho group độc lập không?** Không; lưu tại hosted target.
7. **Maven group có Writable Repository setting không?** Không; dùng hosted trong distributionManagement.
8. **Consumer pull được nhưng CI publish 403 vì sao?** Read và write chịu quyền/route khác nhau.
9. **Layer already exists có phải push thất bại?** Không nhất thiết; Nexus có thể reuse layer.
10. **Writable Docker group dùng Staging moves được không?** Sonatype lưu ý không dùng được với writable repositories là member Docker group.
11. **Có thể dùng một endpoint cho Docker pull và push không?** Có trong entitlement hỗ trợ sau khi chọn Writable Repository.
12. **Không có feature license thì làm gì?** Publish trực tiếp vào hosted và pull qua group.
13. **Có nên cấp publisher credential cho mọi developer?** Không; chỉ cấp cho trusted pipeline/người được phép.
14. **Làm sao xác minh publish target?** Tra hosted repository được chọn và kiểm tra asset ở đó.
15. **Khi nào rollback về hosted URL trực tiếp?** Khi group write route, entitlement, proxy hoặc auth flow chưa đạt yêu cầu.

## Tài liệu tham khảo chính thức

- [Nexus Repository Professional Features – Deployment to Group Repositories](https://help.sonatype.com/en/nexus-repository-pro-features.html): phạm vi Docker/npm, entitlement, endpoint chung và layer reuse.
- [Configurable Repository Fields – Writable Repository](https://help.sonatype.com/en/configurable-repository-fields.html): POST/PUT route tới hosted target và giới hạn group Docker/npm.
- [Pushing Images to a Group Repository](https://help.sonatype.com/en/pushing-images-to-a-group-repository.html): entitlement, Writable Repository, layer reuse và giới hạn Staging moves.
- [Publishing npm Packages](https://help.sonatype.com/en/publishing-npm-packages.html): publish tới npm group bằng Writable Repository và cấu hình registry.
- [Pushing Images](https://help.sonatype.com/en/pushing-images.html): publish Docker tới hosted repository và connector port.
- [Repository Types](https://help.sonatype.com/en/repository-types.html): hosted, proxy, group và member order.
- [Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html): đối chiếu API/schema theo instance.

*Tên repository, host, port, image path, package scope và version trong ví dụ là giả định. Entitlement, feature availability, UI và API có thể phụ thuộc edition/phiên bản. Trước production, xác minh trên đúng Nexus instance, thử publish/pull bằng client thực tế và lưu bằng chứng hosted target đã nhận artifact.*
